import os
import time
import logging
from pathlib import Path
from typing import Literal, Optional, List
from dotenv import load_dotenv
from pydantic import BaseModel, Field
from google import genai
from google.genai import types
from google.genai.errors import APIError

from .prompts import build_system_prompt, build_user_prompt, build_mediator_prompt

# Load .env safely regardless of which folder the Orchestrator runs from
_LOCAL_ENV = Path(__file__).resolve().parent / ".env"
_ROOT_ENV = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(_ROOT_ENV)
load_dotenv(_LOCAL_ENV, override=False)

logger = logging.getLogger(__name__)

REQUIRED_AGENT_KEYS = ("name", "role", "goal", "target_value", "limit_value", "direction")


class _SecondaryTerm(BaseModel):
    term: str = Field(..., description="e.g., delivery_days, signing_bonus, warranty")
    value: str = Field(..., description="e.g., 14 days, $5,000, 3 years")


class _LLMMoveSchema(BaseModel):
    internal_reasoning: str = Field(
        ...,
        description="Private strategic analysis of opponent's move, ZOPA, and concession plan."
    )
    decision_explanation: str = Field(
        ...,
        description="A brief, user-facing explanation of why the agent chose this action. Do not reveal private constraints or hidden strategy."
    )
    action: Literal["offer", "counter", "accept", "walk"]
    proposed_value: Optional[float] = Field(
        None, description="Numeric value for offer/counter/accept; null only for walk."
    )
    secondary_terms: List[_SecondaryTerm] = Field(default_factory=list)
    stance: Literal["aggressive", "firm", "collaborative", "yielding"]
    confidence_score: int = Field(..., ge=1, le=100)
    message: str = Field(..., description="Natural negotiation message (2-4 sentences).")

class GeminiNegotiationLLM:
    def __init__(
        self,
        primary_model: Optional[str] = None,
        fallback_model: Optional[str] = None,
        temperature: float = 0.65,
    ):
        api_key = os.getenv("GEMINI_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "Missing GEMINI_API_KEY. Set it in repo root .env or llm_engine/.env"
            )

        self.client = genai.Client(
            api_key=api_key,
            http_options=types.HttpOptions(timeout=20_000),
        )
        self.primary_model = primary_model or os.getenv("GEMINI_PRIMARY_MODEL", "gemini-3.5-flash-lite")
        self.fallback_model = fallback_model or os.getenv("GEMINI_FALLBACK_MODEL", "gemini-3.8-flash")
        self.temperature = temperature

    @staticmethod
    def _validate_agent_input(agent: dict) -> None:
        missing = [k for k in REQUIRED_AGENT_KEYS if k not in agent]
        if missing:
            raise ValueError(f"Agent dict is missing required keys: {missing}")
        if agent["direction"] not in ("lower_is_better", "higher_is_better"):
            raise ValueError("agent['direction'] must be 'lower_is_better' or 'higher_is_better'")

    def generate_move(
        self,
        agent: dict,
        scenario_name: str,
        unit: str,
        history: list[dict],
        current_round: int = 1,
        max_rounds: int = 10,
        last_offer: float | None = None,
        mediator_note: str | None = None,
        error_feedback: str | None = None,
    ) -> dict:
        """
        Generates a strictly structured negotiation move dict for the active agent.
        Designed to be called directly by the Orchestrator on every AI turn.
        """
        self._validate_agent_input(agent)

        system_prompt = build_system_prompt(agent, unit)
        user_prompt = build_user_prompt(
            agent_name=agent["name"],
            scenario_name=scenario_name,
            unit=unit,
            history=history,
            current_round=current_round,
            max_rounds=max_rounds,
            last_offer=last_offer,
            mediator_note=mediator_note,
            error_feedback=error_feedback,
        )

        start_time = time.perf_counter()
        last_error = None

        for model_name in (self.primary_model, self.fallback_model):
            for attempt in range(3):
                try:
                    response = self.client.models.generate_content(
                        model=model_name,
                        contents=user_prompt,
                        config=types.GenerateContentConfig(
                            system_instruction=system_prompt,
                            response_mime_type="application/json",
                            response_schema=_LLMMoveSchema,
                            temperature=self.temperature,
                        ),
                    )
                    parsed = response.parsed or _LLMMoveSchema.model_validate_json(response.text)
                    result = parsed.model_dump()
                    result["model_used"] = model_name
                    result["latency_ms"] = round((time.perf_counter() - start_time) * 1000)

                    # Extract token usage from Gemini response metadata
                    token_usage = self._extract_token_usage(response, system_prompt, user_prompt, result.get("message", ""))
                    result["token_usage"] = token_usage

                    return result

                except APIError as e:
                    last_error = e
                    code = getattr(e, "code", None)
                    if code == 429:
                        wait = 2 ** attempt  # 1s, 2s, 4s
                        logger.warning(f"429 rate limit on {model_name}. Retrying in {wait}s...")
                        time.sleep(wait)
                        continue
                    # On 503 (high demand) or other API errors, fail over immediately for low latency
                    logger.warning(f"APIError ({code}) on {model_name}. Failing over to next model.")
                    break
                except Exception as e:
                    last_error = e
                    logger.warning(f"Parsing/runtime error on {model_name} (attempt {attempt + 1}): {e}")
                    if attempt < 1:
                        continue
                    break

        raise RuntimeError(f"Gemini LLM call failed across all models: {last_error}")

    @staticmethod
    def _estimate_tokens(text: str) -> int:
        """Estimate token count from text length (roughly 4 chars per token)."""
        if not text:
            return 0
        return max(1, len(text) // 4)

    def _extract_token_usage(self, response, system_prompt, user_prompt, output_text):
        """Extract token usage from Gemini response, with fallback estimation.

        Returns dict with: input_tokens, output_tokens, total_tokens, is_estimated
        """
        usage_metadata = getattr(response, "usage_metadata", None)

        if usage_metadata is not None:
            input_tokens = getattr(usage_metadata, "prompt_token_count", None)
            output_tokens = getattr(usage_metadata, "candidates_token_count", None)

            if input_tokens is not None and output_tokens is not None:
                return {
                    "input_tokens": int(input_tokens),
                    "output_tokens": int(output_tokens),
                    "total_tokens": int(input_tokens) + int(output_tokens),
                    "is_estimated": False,
                }

        # Fallback: estimate from text length
        input_text = (system_prompt or "") + (user_prompt or "")
        input_tokens = self._estimate_tokens(input_text)
        output_tokens = self._estimate_tokens(output_text or "")
        return {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "is_estimated": True,
        }

    def generate_mediator_hint(self, scenario_name: str, unit: str, history: list[dict]) -> dict:
        """Generates a neutral deadlock-resolution suggestion when stall threshold is hit.

        Returns a dict with 'hint' (str) and 'token_usage' (dict).
        """
        prompt = build_mediator_prompt(scenario_name, unit, history)
        for model_name in (self.primary_model, self.fallback_model):
            try:
                response = self.client.models.generate_content(
                    model=model_name,
                    contents=prompt,
                    config=types.GenerateContentConfig(temperature=0.5),
                )
                if response.text:
                    hint = response.text.strip()
                    token_usage = self._extract_token_usage(response, "", prompt, hint)
                    return {"hint": hint, "token_usage": token_usage}
            except Exception as e:
                logger.warning(f"Mediator call failed on {model_name}: {e}")
        hint = "Both parties are close—consider splitting the remaining gap or trading a secondary term like delivery timeline."
        input_tokens = self._estimate_tokens(prompt)
        output_tokens = self._estimate_tokens(hint)
        token_usage = {
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "total_tokens": input_tokens + output_tokens,
            "is_estimated": True,
        }
        return {"hint": hint, "token_usage": token_usage}