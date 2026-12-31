import json
import os
from pathlib import Path
import re
from typing import Any, Optional
import urllib.error
import urllib.request
import uuid

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from .database import get_session, init_db, list_sessions, save_session
from .orchestrator import Orchestrator
from .scenarios import SCENARIO_PRESETS, build_session, list_scenarios
from .schemas import (
    Agent,
    MoveAction,
    NegotiationMove,
    NegotiationSession,
    NegotiationStatus,
    Offer,
)

app = FastAPI(
    title="Negotia AI Backend",
    description="Multi-Agent Negotiation Simulator API",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:5174",
        "http://127.0.0.1:5174",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()

# Active in-memory orchestrators for step-by-step live frontend sessions
ACTIVE_SESSIONS: dict[str, tuple[Orchestrator, str]] = {}


class AgentInput(BaseModel):
    agent_id: str
    name: str
    role: str
    goals: list[str] = Field(default_factory=list)
    personality: str = "Collaborative"
    color: Optional[str] = None
    target_value: Optional[float] = None
    limit_value: Optional[float] = None
    direction: Optional[str] = None
    unit: Optional[str] = None


class StartSessionRequest(BaseModel):
    scenario_id: str = "vendor"
    scenario_name: Optional[str] = None
    max_rounds: int = 6
    mode: str = "Simulation"
    context: str = ""
    agents: Optional[list[AgentInput]] = None


class HumanMoveRequest(BaseModel):
    sender_id: str
    message: str
    action: Optional[str] = None
    offer_amount: Optional[float] = None


class EndSessionRequest(BaseModel):
    status: str = "agreement"


class TranscribeRequest(BaseModel):
    audio_base64: str
    mime_type: str = "audio/webm"


def _load_env_value(*keys: str) -> Optional[str]:
    for key in keys:
        val = os.getenv(key)
        if val and val.strip():
            return val.strip()

    root = Path(__file__).resolve().parent.parent
    candidate_files = [
        root / ".env",
        root / "llm_engine" / ".env",
        root / "backend" / ".env",
    ]
    for env_path in candidate_files:
        if not env_path.exists():
            continue
        try:
            for raw_line in env_path.read_text(encoding="utf-8").splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#") or "=" not in line:
                    continue
                k, v = line.split("=", 1)
                k = k.strip()
                v = v.strip().strip('"').strip("'")
                if k in keys and v:
                    return v
        except OSError:
            continue
    return None


def _transcribe_with_gemini(audio_base64: str, mime_type: str) -> str:
    api_key = _load_env_value("GEMINI_API_KEY", "GOOGLE_API_KEY")
    if not api_key:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY not found in environment or .env file.",
        )

    clean_mime = (mime_type or "audio/webm").split(";")[0].strip().lower()
    if not clean_mime or clean_mime == "application/octet-stream":
        clean_mime = "audio/webm"

    preferred_model = _load_env_value("GEMINI_MODEL")
    models: list[str] = []
    for m in (preferred_model, "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-2.5-flash"):
        if m and m not in models:
            models.append(m)

    payload = {
        "contents": [
            {
                "parts": [
                    {
                        "text": (
                            "Transcribe this spoken negotiation response accurately in English. "
                            "Format numbers and currency values cleanly as digits (e.g., 50000, 88000, 9.5 LPA). "
                            "Return ONLY the plain transcript text with no quotes, labels, or extra commentary."
                        )
                    },
                    {
                        "inline_data": {
                            "mime_type": clean_mime,
                            "data": audio_base64,
                        }
                    },
                ]
            }
        ]
    }
    body = json.dumps(payload).encode("utf-8")

    last_error = "Unknown transcription error"
    for model in models:
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={api_key}"
        )
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=25) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            candidates = data.get("candidates") or []
            if not candidates:
                last_error = f"{model} returned no candidates."
                continue
            parts = candidates[0].get("content", {}).get("parts") or []
            text = " ".join(p.get("text", "") for p in parts if isinstance(p, dict)).strip()
            if text:
                return text
            last_error = f"{model} returned empty transcript."
        except urllib.error.HTTPError as exc:
            err_body = exc.read().decode("utf-8", errors="ignore")
            last_error = f"{model} HTTP {exc.code}: {err_body[:200]}"
            continue
        except Exception as exc:
            last_error = f"{model} error: {exc}"
            continue

    raise HTTPException(status_code=502, detail=f"Voice transcription failed: {last_error}")


def _serialize_session(session: NegotiationSession, mode: str = "Simulation") -> dict[str, Any]:
    next_agent_id = (
        session.agents[session.current_agent_index % len(session.agents)].agent_id
        if session.status == NegotiationStatus.ONGOING and session.agents
        else None
    )
    return {
        "session_id": session.session_id,
        "scenario_name": session.scenario_name,
        "mode": mode,
        "status": session.status.value,
        "current_round": min(session.current_round, session.max_rounds),
        "rounds_completed": min(session.current_round, session.max_rounds),
        "max_rounds": session.max_rounds,
        "current_agent_index": session.current_agent_index,
        "next_agent_id": next_agent_id,
        "outcome_reason": session.outcome_reason,
        "mediator_interventions": session.mediator_interventions,
        "deadlock_detected": session.deadlock_detected,
        "deadlock_round": session.deadlock_round,
        "deadlock_reason": session.deadlock_reason,
        "deadlock_resolution": session.deadlock_resolution,
        "concession_metrics": session.concession_metrics,
        "agents": [agent.model_dump() for agent in session.agents],
        "history": [
            {
                "round_number": m.round_number,
                "sender_id": m.sender_id,
                "decision": m.decision,
                "rationale": getattr(m, "rationale", None),
                "offer_amount": m.offer.amount if m.offer else None,
                "offer_terms": m.offer.terms if m.offer else None,
                "content": m.content,
                "timestamp": m.timestamp.isoformat(),
            }
            for m in session.history
        ],
    }


def _extract_number(text: str) -> Optional[float]:
    match = re.search(r"(\d[\d,]*(?:\.\d+)?)", text)
    if not match:
        return None
    try:
        return float(match.group(1).replace(",", ""))
    except ValueError:
        return None


def _deterministic_fallback_step(orchestrator: Orchestrator) -> None:
    """Fallback move when upstream Gemini models are temporarily unavailable (503/504/429)."""
    session = orchestrator.session
    agent = orchestrator.get_next_agent()
    if agent is None:
        return

    direction = agent.constraints.get("direction", "lower_is_better")
    target = float(agent.constraints.get("target_value", 80.0))
    limit = float(agent.constraints.get("limit_value", 100.0))
    unit = agent.constraints.get("unit", "")

    other_offer = None
    my_last_offer = None
    for msg in reversed(session.history):
        if msg.offer and msg.offer.amount is not None:
            if msg.sender_id == agent.agent_id and my_last_offer is None:
                my_last_offer = float(msg.offer.amount)
            elif msg.sender_id not in (agent.agent_id, "MEDIATOR") and other_offer is None:
                other_offer = float(msg.offer.amount)

    factor = {"Aggressive": 0.25, "Risk-averse": 0.35}.get(agent.personality, 0.5)
    fmt = lambda v: f"{int(round(v)):,}" if abs(v) >= 1000 else f"{round(v, 1)}"
    unit_suffix = f" {unit}" if unit else ""

    if other_offer is None:
        amount = round(target) if abs(target) >= 1000 else round(target, 1)
        action = MoveAction.OFFER
        text = f"To open discussions from my side, I propose {fmt(amount)}{unit_suffix} as a fair starting point."
        offer = Offer(amount=float(amount), terms={}, description=text)
    else:
        acceptable = (
            (direction == "lower_is_better" and other_offer <= limit)
            or (direction == "higher_is_better" and other_offer >= limit)
        )
        near_target = (
            (direction == "lower_is_better" and other_offer <= target + (limit - target) * 0.65)
            or (direction == "higher_is_better" and other_offer >= target - (target - limit) * 0.65)
        )
        if acceptable and (near_target or session.current_round >= session.max_rounds - 1):
            action = MoveAction.ACCEPT
            text = f"That works within my constraints. I accept the proposal of {fmt(other_offer)}{unit_suffix}."
            offer = None
        else:
            anchor = my_last_offer if my_last_offer is not None else target
            if direction == "lower_is_better":
                proposed = anchor + (other_offer - anchor) * factor
                proposed = min(limit, max(target, proposed))
            else:
                proposed = anchor - (anchor - other_offer) * factor
                proposed = max(limit, min(target, proposed))
            amount = round(proposed) if abs(proposed) >= 1000 else round(proposed, 1)
            action = MoveAction.COUNTEROFFER
            text = (
                f"I appreciate the offer, though I need terms closer to my goals. "
                f"I can move to {fmt(amount)}{unit_suffix} if we can align on delivery and terms."
            )
            offer = Offer(amount=float(amount), terms={}, description=text)

    move = NegotiationMove(
        sender_id=agent.agent_id,
        action=action,
        message=text,
        offer=offer,
        rationale="Deterministic constraint-based fallback during upstream LLM outage",
    )
    orchestrator._update_state(agent, move)

    if action == MoveAction.ACCEPT:
        session.status = NegotiationStatus.AGREEMENT
        session.outcome_reason = f"{agent.name} accepted the latest proposal."
    else:
        orchestrator.move_to_next_agent()
        if session.status == NegotiationStatus.ONGOING:
            orchestrator._check_deadlock()


@app.get("/")
def home():
    return {
        "message": "Negotia AI Backend is running",
        "status": "success",
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "Negotia AI",
        "database": "sqlite (negotia.db)",
    }


@app.post("/transcribe")
def transcribe_audio(req: TranscribeRequest):
    if not req.audio_base64.strip():
        raise HTTPException(status_code=400, detail="Empty audio payload.")
    transcript = _transcribe_with_gemini(req.audio_base64.strip(), req.mime_type)
    return {"text": transcript}


@app.get("/scenarios")
def get_available_scenarios():
    return {"scenarios": list_scenarios()}


@app.get("/sessions")
def get_saved_sessions():
    return {"sessions": list_sessions()}


@app.get("/sessions/{session_id}")
def get_saved_session_detail(session_id: str):
    if session_id in ACTIVE_SESSIONS:
        orchestrator, mode = ACTIVE_SESSIONS[session_id]
        return _serialize_session(orchestrator.session, mode)
    session = get_session(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    return session


@app.post("/sessions/start")
def start_session(req: StartSessionRequest):
    scenario_key = req.scenario_id.strip().lower()
    extra_context = req.context.strip()

    if scenario_key in SCENARIO_PRESETS:
        session = build_session(scenario_key, max_rounds=req.max_rounds)
        preset_agents = {a.agent_id: a for a in session.agents}
        base_unit = session.agents[0].constraints.get("unit", "INR")
        base_target = float(session.agents[0].constraints.get("target_value", 80.0))
        base_limit = float(session.agents[0].constraints.get("limit_value", 100.0))

        if req.agents:
            updated_agents: list[Agent] = []
            for idx, item in enumerate(req.agents):
                if item.agent_id in preset_agents:
                    agent = preset_agents[item.agent_id].model_copy(deep=True)
                    agent.personality = item.personality or agent.personality
                    if item.name:
                        agent.name = item.name
                else:
                    direction = "lower_is_better" if idx % 2 == 0 else "higher_is_better"
                    low_val, high_val = min(base_target, base_limit), max(base_target, base_limit)
                    target = low_val if direction == "lower_is_better" else high_val
                    limit = high_val if direction == "lower_is_better" else low_val
                    constraints: dict[str, Any] = {
                        "direction": direction,
                        "target_value": target,
                        "limit_value": limit,
                        "unit": base_unit,
                    }
                    if direction == "lower_is_better":
                        constraints["max_offer"] = limit
                    else:
                        constraints["min_offer"] = limit
                    agent = Agent(
                        agent_id=item.agent_id,
                        name=item.name,
                        role=item.role,
                        goals=item.goals or ["Negotiate fair and practical terms."],
                        personality=item.personality or "Collaborative",
                        constraints=constraints,
                    )
                if extra_context:
                    agent.goals = [*agent.goals, f"Additional context: {extra_context}"]
                updated_agents.append(agent)
            session.agents = updated_agents
        elif extra_context:
            for agent in session.agents:
                agent.goals = [*agent.goals, f"Additional context: {extra_context}"]
    else:
        raw_agents = req.agents or [
            AgentInput(agent_id="initiator", name="Initiator", role="Initiating party"),
            AgentInput(agent_id="counterparty", name="Counterparty", role="Counterparty"),
        ]
        built_agents: list[Agent] = []
        for idx, item in enumerate(raw_agents):
            direction = item.direction or ("lower_is_better" if idx % 2 == 0 else "higher_is_better")
            if direction == "lower_is_better":
                target = item.target_value if item.target_value is not None else 75.0
                limit = item.limit_value if item.limit_value is not None else 100.0
                constraints = {
                    "direction": direction,
                    "target_value": target,
                    "limit_value": limit,
                    "max_offer": limit,
                    "unit": item.unit or "Value Points",
                }
            else:
                target = item.target_value if item.target_value is not None else 110.0
                limit = item.limit_value if item.limit_value is not None else 80.0
                constraints = {
                    "direction": direction,
                    "target_value": target,
                    "limit_value": limit,
                    "min_offer": limit,
                    "unit": item.unit or "Value Points",
                }
            goals = list(item.goals) or ["Reach a balanced agreement aligned with your role."]
            if extra_context:
                goals.append(f"Additional context: {extra_context}")
            built_agents.append(
                Agent(
                    agent_id=item.agent_id,
                    name=item.name,
                    role=item.role,
                    goals=goals,
                    personality=item.personality or "Collaborative",
                    constraints=constraints,
                )
            )
        session = NegotiationSession(
            session_id=f"custom-{uuid.uuid4().hex[:8]}",
            scenario_name=req.scenario_name or "Custom Negotiation",
            agents=built_agents,
            max_rounds=req.max_rounds,
        )

    orchestrator = Orchestrator(session)
    ACTIVE_SESSIONS[session.session_id] = (orchestrator, req.mode)
    return _serialize_session(session, req.mode)


@app.post("/sessions/{session_id}/step")
def step_session(session_id: str):
    if session_id not in ACTIVE_SESSIONS:
        raise HTTPException(status_code=404, detail="Active session not found")

    orchestrator, mode = ACTIVE_SESSIONS[session_id]
    if orchestrator.session.status != NegotiationStatus.ONGOING:
        return _serialize_session(orchestrator.session, mode)

    try:
        orchestrator.step()
    except Exception as exc:
        err_text = str(exc)
        if any(code in err_text for code in ("503", "504", "429", "UNAVAILABLE", "DEADLINE_EXCEEDED", "overloaded")):
            print(f"[FALLBACK] Upstream Gemini unavailable ({exc}). Running deterministic strategy turn.")
            _deterministic_fallback_step(orchestrator)
        else:
            raise HTTPException(status_code=502, detail=f"Agent turn failed: {exc}") from exc

    save_session(orchestrator.session, mode=mode)
    if orchestrator.session.status != NegotiationStatus.ONGOING:
        ACTIVE_SESSIONS.pop(session_id, None)

    return _serialize_session(orchestrator.session, mode)


@app.post("/sessions/{session_id}/human-move")
def submit_human_move(session_id: str, req: HumanMoveRequest):
    if session_id not in ACTIVE_SESSIONS:
        raise HTTPException(status_code=404, detail="Active session not found")

    orchestrator, mode = ACTIVE_SESSIONS[session_id]
    session = orchestrator.session
    if session.status != NegotiationStatus.ONGOING:
        return _serialize_session(session, mode)

    agent = orchestrator.get_next_agent()
    if agent is None:
        return _serialize_session(session, mode)

    text = req.message.strip()
    lower = text.lower()
    amount = req.offer_amount if req.offer_amount is not None else _extract_number(text)

    action_lookup = {
        "offer": MoveAction.OFFER,
        "counteroffer": MoveAction.COUNTEROFFER,
        "accept": MoveAction.ACCEPT,
        "reject": MoveAction.REJECT,
        "walk_away": MoveAction.WALK_AWAY,
    }
    if req.action and req.action.lower() in action_lookup:
        action = action_lookup[req.action.lower()]
    elif any(k in lower for k in ("i accept", "we accept", "accept the", "agreed", "deal!")):
        action = MoveAction.ACCEPT
    elif any(k in lower for k in ("walk away", "walking away", "no deal")):
        action = MoveAction.WALK_AWAY
    elif amount is not None:
        action = MoveAction.COUNTEROFFER if session.history else MoveAction.OFFER
    else:
        action = MoveAction.COUNTEROFFER if session.history else MoveAction.OFFER

    offer = (
        Offer(amount=float(amount), terms={}, description=text)
        if amount is not None and action in (MoveAction.OFFER, MoveAction.COUNTEROFFER)
        else None
    )

    move = NegotiationMove(
        sender_id=agent.agent_id,
        action=action,
        message=text,
        offer=offer,
        rationale="Human participant move",
    )

    orchestrator._update_state(agent, move)

    if action == MoveAction.ACCEPT:
        session.status = NegotiationStatus.AGREEMENT
        session.outcome_reason = f"{agent.name} accepted the latest proposal."
    elif action == MoveAction.WALK_AWAY:
        session.status = NegotiationStatus.BREAKDOWN
        session.outcome_reason = f"{agent.name} walked away."
    else:
        orchestrator.move_to_next_agent()
        if session.status == NegotiationStatus.ONGOING:
            orchestrator._check_deadlock()

    save_session(session, mode=mode)
    if session.status != NegotiationStatus.ONGOING:
        ACTIVE_SESSIONS.pop(session_id, None)

    return _serialize_session(session, mode)


@app.post("/sessions/{session_id}/end")
def end_session(session_id: str, req: EndSessionRequest):
    if session_id not in ACTIVE_SESSIONS:
        saved = get_session(session_id)
        if saved is not None:
            return saved
        raise HTTPException(status_code=404, detail="Active session not found")

    orchestrator, mode = ACTIVE_SESSIONS.pop(session_id)
    if req.status.lower() == "agreement":
        orchestrator.mark_agreement()
    else:
        orchestrator.mark_breakdown()
    save_session(orchestrator.session, mode=mode)
    return _serialize_session(orchestrator.session, mode)