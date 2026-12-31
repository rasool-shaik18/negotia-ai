from .schemas import (
    NegotiationSession,
    Message,
    NegotiationStatus,
    MoveAction,
    NegotiationMove,
    Offer,
)
from .prompt_engine import PromptEngine
from .validator import MoveValidator
from .mediator import Mediator
from .database import save_session
from .token_tracker import TokenTracker

from deadlock_module.deadlock_detector import (
    BREAKDOWN as DETECTOR_BREAKDOWN,
    RESOLUTION_SUGGESTED,
    DeadlockDetector,
)


class Orchestrator:
    """Coordinates negotiation turns, Gemini calls, validation and outcomes."""

    def __init__(
        self,
        session: NegotiationSession,
        llm_engine=None,
        max_retries: int = 2,
        deadlock_rounds: int = 2,
        deadlock_min_progress: float | None = None,
    ):
        self.session = session
        self.llm_engine = llm_engine
        self.max_retries = max_retries
        self.deadlock_rounds = deadlock_rounds
        self.prompt_engine = PromptEngine()
        self.validator = MoveValidator()
        self.mediator = Mediator()
        self._stagnant_rounds = 0
        self.token_tracker = TokenTracker()

        resolved_min_progress = (
            deadlock_min_progress
            if deadlock_min_progress is not None
            else self._compute_scale_min_progress()
        )
        self.deadlock_detector = DeadlockDetector(
            stall_threshold=deadlock_rounds,
            min_progress=resolved_min_progress,
            max_rounds=session.max_rounds,
        )
        self._last_deadlock_round_checked = 0

    def _compute_scale_min_progress(self) -> float:
        """Pick a realistic progress threshold matching the scenario's numeric scale."""
        values = []
        for agent in self.session.agents:
            for key in ("target_value", "limit_value"):
                val = agent.constraints.get(key)
                if val is not None:
                    values.append(float(val))
        if not values:
            return 1.0
        max_val = max(abs(v) for v in values)
        if max_val >= 1000:
            return max(100.0, round(max_val * 0.01, 2))
        return max(0.05, round(max_val * 0.02, 2))

    def get_next_agent(self):
        if self.session.status != NegotiationStatus.ONGOING:
            return None

        if not self.session.agents:
            return None

        self.session.current_agent_index %= len(self.session.agents)
        return self.session.agents[self.session.current_agent_index]

    def move_to_next_agent(self):
        if not self.session.agents:
            return

        self.session.current_agent_index += 1

        if self.session.current_agent_index >= len(self.session.agents):
            self.session.current_agent_index = 0
            self.session.current_round += 1

            if self.session.current_round > self.session.max_rounds:
                self.session.status = NegotiationStatus.BREAKDOWN
                self.session.outcome_reason = "Maximum negotiation rounds reached."

    def _get_last_opponent_offer(self, agent):
        for message in reversed(self.session.history):
            if message.sender_id != agent.agent_id:
                if message.offer and message.offer.amount is not None:
                    return message.offer.amount
        return None

    def _generate_valid_move(self, agent):
        from llm_engine import GeminiNegotiationLLM

        constraints = agent.constraints

        direction = constraints.get("direction")
        limit_value = constraints.get("limit_value")
        target_value = constraints.get("target_value")

        if direction not in ("lower_is_better", "higher_is_better"):
            raise ValueError("Agent direction is missing or invalid.")

        if limit_value is None or target_value is None:
            raise ValueError(
                "Agent must have target_value and limit_value in constraints."
            )

        agent_data = {
            "name": agent.name,
            "role": agent.role,
            "goal": " ".join(agent.goals),
            "target_value": float(target_value),
            "limit_value": float(limit_value),
            "direction": direction,
            "personality": agent.personality.lower(),
        }

        history = [
            {
                "round": item.round_number,
                "speaker": item.sender_id,
                "action": item.decision or "offer",
                "proposed_value": (
                    item.offer.amount if item.offer else None
                ),
                "message": item.content,
            }
            for item in self.session.history
        ]

        last_offer = self._get_last_opponent_offer(agent)

        llm = GeminiNegotiationLLM()
        errors = []

        for attempt in range(self.max_retries + 1):
            try:
                result = llm.generate_move(
                    agent=agent_data,
                    scenario_name=self.session.scenario_name,
                    unit=constraints.get("unit", "INR"),
                    history=history,
                    current_round=self.session.current_round,
                    max_rounds=self.session.max_rounds,
                    last_offer=last_offer,
                )

                token_usage = result.get("token_usage", {})
                if token_usage:
                    self.token_tracker.track_turn(
                        turn_number=self.session.current_round,
                        call_type="agent_move",
                        input_tokens=token_usage.get("input_tokens", 0),
                        output_tokens=token_usage.get("output_tokens", 0),
                        is_estimated=token_usage.get("is_estimated", True),
                    )

                action_map = {
                    "offer": MoveAction.OFFER,
                    "counter": MoveAction.COUNTEROFFER,
                    "counteroffer": MoveAction.COUNTEROFFER,
                    "accept": MoveAction.ACCEPT,
                    "reject": MoveAction.REJECT,
                    "walk": MoveAction.WALK_AWAY,
                    "walk_away": MoveAction.WALK_AWAY,
                }

                action_text = str(result.get("action", "")).lower().strip()
                action = action_map.get(action_text)

                if action is None:
                    raise ValueError("Unknown action returned by Gemini.")

                unit_label = constraints.get("unit", "INR")

                # Hard reservation-price guardrail: prevent accepting offers past limit_value
                if action == MoveAction.ACCEPT and last_offer is not None:
                    violates_limit = (
                        (direction == "higher_is_better" and float(last_offer) < float(limit_value))
                        or (direction == "lower_is_better" and float(last_offer) > float(limit_value))
                    )
                    if violates_limit:
                        if attempt < self.max_retries:
                            raise ValueError(
                                f"Cannot accept {last_offer}: violates {agent.name}'s limit of {limit_value}."
                            )
                        action = MoveAction.COUNTEROFFER
                        result["proposed_value"] = float(limit_value)
                        result["message"] = (
                            f"I cannot accept {float(last_offer):g} {unit_label} because it exceeds my "
                            f"approved limit. I need to hold firm at {float(limit_value):g} {unit_label}."
                        )
                        result["decision_explanation"] = (
                            f"Guardrail prevented accepting {last_offer}, which violates the hard reservation limit of {limit_value}."
                        )

                offer = None

                if action in (MoveAction.OFFER, MoveAction.COUNTEROFFER):
                    amount = result.get("proposed_value")

                    if amount is None:
                        raise ValueError("Gemini returned no offer amount.")

                    terms = result.get("secondary_terms") or {}

                    if isinstance(terms, list):
                        terms = {
                            str(item.get("term", f"term_{i + 1}")):
                            item.get("value")
                            for i, item in enumerate(terms)
                            if isinstance(item, dict)
                        }

                    if not isinstance(terms, dict):
                        terms = {}

                    offer = {
                        "amount": float(amount),
                        "terms": terms,
                        "description": result.get("message", ""),
                    }

                raw_move = {
                    "sender_id": agent.agent_id,
                    "action": action.value,
                    "message": result.get("message", ""),
                    "offer": offer,
                    "rationale": result.get("decision_explanation", ""),
                }

                return self.validator.validate(raw_move, agent)

            except Exception as exc:
                errors.append(str(exc))

        raise ValueError(
            "Gemini move failed: " + " | ".join(errors)
        )

    def _update_state(self, agent, move: NegotiationMove):
        offer = move.offer

        if offer and offer.amount is not None:
            previous = self.session.last_offer_by_agent.get(agent.agent_id)

            if previous is not None:
                concession = abs(previous - offer.amount)
                self.session.concession_metrics.setdefault(
                    agent.agent_id, []
                ).append(concession)

            self.session.last_offer_by_agent[agent.agent_id] = offer.amount

        self.session.history.append(
            Message(
                sender_id=agent.agent_id,
                content=move.message,
                round_number=self.session.current_round,
                offer=offer,
                decision=move.action.value,
                rationale=move.rationale,
            )
        )

    def _latest_side_offers(self):
        buyer_ids = {
            agent.agent_id
            for agent in self.session.agents
            if agent.constraints.get("direction") == "lower_is_better"
        }
        seller_ids = {
            agent.agent_id
            for agent in self.session.agents
            if agent.constraints.get("direction") == "higher_is_better"
        }

        buyer_offer = None
        seller_offer = None
        for message in reversed(self.session.history):
            if message.sender_id == "MEDIATOR":
                continue
            if not message.offer or message.offer.amount is None:
                continue
            if buyer_offer is None and message.sender_id in buyer_ids:
                buyer_offer = message.offer.amount
            elif seller_offer is None and message.sender_id in seller_ids:
                seller_offer = message.offer.amount
            if buyer_offer is not None and seller_offer is not None:
                break

        return buyer_offer, seller_offer

    def _format_value(self, value: float, unit: str) -> str:
        lower = unit.lower()
        if "lpa" in lower:
            return f"₹{round(value, 2):g} LPA"
        if "lakh" in lower:
            return f"₹{round(value, 2):g} lakh"
        if "inr" in lower or abs(value) >= 1000:
            return f"₹{int(round(value)):,}"
        return f"{round(value, 2):g} {unit}".strip()

    def _build_deadlock_overcome_message(
        self,
        buyer_offer: float,
        seller_offer: float,
        suggested_amount: float,
    ) -> tuple[str, str]:
        unit = self.session.agents[0].constraints.get("unit", "") if self.session.agents else ""
        levers = []
        for agent in self.session.agents:
            for item in agent.constraints.get("secondary_priorities", []):
                if item not in levers:
                    levers.append(item)

        lever_text = ", ".join(levers[:3]) if levers else "delivery timelines, payment terms, or bonuses"
        gap = abs(seller_offer - buyer_offer)

        b_str = self._format_value(buyer_offer, unit)
        s_str = self._format_value(seller_offer, unit)
        m_str = self._format_value(suggested_amount, unit)
        g_str = self._format_value(gap, unit)

        content = (
            f"DEADLOCK DETECTED: Offers have stalled between {b_str} and {s_str} "
            f"(gap: {g_str}) with minimal concession progress across consecutive rounds. "
            f"HOW TO OVERCOME: Bridge the gap toward {m_str} and unlock value by trading "
            f"secondary terms ({lever_text}) as the negotiation continues."
        )
        rationale = (
            f"Detected stagnant gap ({g_str}) across {self.deadlock_rounds} rounds. "
            f"Injected midpoint anchor ({m_str}) and multi-issue trade-offs ({lever_text}) "
            f"to help parties break the impasse without aborting the session."
        )
        return content, rationale

    def _check_deadlock(self):
        if self.session.current_round > self.session.max_rounds:
            self.session.status = NegotiationStatus.BREAKDOWN
            self.session.outcome_reason = "Maximum negotiation rounds reached."
            return True

        # Feed the detector once per completed round
        completed_rounds = self.session.current_round - 1
        if completed_rounds < 1 or completed_rounds == self._last_deadlock_round_checked:
            return False

        buyer_offer, seller_offer = self._latest_side_offers()
        if buyer_offer is None or seller_offer is None:
            return False
        if buyer_offer < 0 or seller_offer < 0:
            return False

        self._last_deadlock_round_checked = completed_rounds
        result = self.deadlock_detector.check_deadlock(
            round_number=completed_rounds,
            buyer_offer=buyer_offer,
            seller_offer=seller_offer,
        )
        self._stagnant_rounds = result.stalled_rounds

        # Always give mediation a chance before ending in breakdown while rounds remain
        should_mediate = (
            result.status == RESOLUTION_SUGGESTED
            or (
                result.status == DETECTOR_BREAKDOWN
                and self.session.mediator_interventions == 0
                and self.session.current_round <= self.session.max_rounds
            )
        )

<<<<<<< HEAD
        if result.status == RESOLUTION_SUGGESTED:
            self.session.deadlock_detected = True
            self.session.deadlock_round = completed_rounds
            self.session.deadlock_reason = result.explanation
            self.session.deadlock_resolution = result.resolution_price
=======
        if should_mediate:
>>>>>>> feature/deadlock-voice-ui
            suggested = self.mediator.intervene(self.session)
            if suggested is not None:
                offer = suggested
            else:
                midpoint = (
                    result.resolution_price
                    if result.resolution_price is not None
                    else round((buyer_offer + seller_offer) / 2, 2)
                )
                offer = Offer(
                    amount=midpoint,
                    description="Mediator's suggested compromise midpoint",
                    terms={"mediator_suggestion": True},
                )
                self.session.mediator_interventions += 1

            content, rationale = self._build_deadlock_overcome_message(
                buyer_offer=buyer_offer,
                seller_offer=seller_offer,
                suggested_amount=offer.amount,
            )

            self.session.history.append(
                Message(
                    sender_id="MEDIATOR",
                    content=content,
                    round_number=self.session.current_round,
                    offer=offer,
                    decision="mediator_suggestion",
                    rationale=rationale,
                )
            )
            # Reset stall counter so negotiation continues after mediator guidance
            self.deadlock_detector._stalled_count = 0
            self._stagnant_rounds = 0
            return True

        if result.status == DETECTOR_BREAKDOWN:
            self.session.status = NegotiationStatus.BREAKDOWN
            self.session.outcome_reason = result.explanation
            return True

        return False

    def step(self):
        agent = self.get_next_agent()

        if agent is None:
            return None

        move = self._generate_valid_move(agent)
        self._update_state(agent, move)

        if move.action == MoveAction.ACCEPT:
            self.session.status = NegotiationStatus.AGREEMENT
            self.session.outcome_reason = (
                f"{agent.name} accepted the latest proposal."
            )
            self.session.token_usage = self._build_token_usage_model()
            return move

        if move.action == MoveAction.WALK_AWAY:
            self.session.status = NegotiationStatus.BREAKDOWN
            self.session.outcome_reason = f"{agent.name} walked away."
            self.session.token_usage = self._build_token_usage_model()
            return move

        self.move_to_next_agent()

        if self.session.status == NegotiationStatus.ONGOING:
            self._check_deadlock()

        self.session.token_usage = self._build_token_usage_model()

        return move

    def _build_token_usage_model(self):
        """Build a TokenUsage pydantic model from the tracker data."""
        from .schemas import TokenUsage

        data = self.token_tracker.to_dict()
        return TokenUsage(
            total_tokens=data.get("total_tokens", 0),
            input_tokens=data.get("input_tokens", 0),
            output_tokens=data.get("output_tokens", 0),
            actual_total_tokens=data.get("actual_total_tokens", 0),
            actual_input_tokens=data.get("actual_input_tokens", 0),
            actual_output_tokens=data.get("actual_output_tokens", 0),
            estimated_total_tokens=data.get("estimated_total_tokens", 0),
            estimated_input_tokens=data.get("estimated_input_tokens", 0),
            estimated_output_tokens=data.get("estimated_output_tokens", 0),
            turns=data.get("turns", []),
        )

    def run(self):
        while self.session.status == NegotiationStatus.ONGOING:
            self.step()

        save_session(self.session)
        self.session.token_usage = self._build_token_usage_model()

        return {
            "session_id": self.session.session_id,
            "status": self.session.status.value,
            "rounds_completed": self.session.current_round,
            "message_count": len(self.session.history),
            "outcome_reason": self.session.outcome_reason,
            "concession_metrics": self.session.concession_metrics,
            "mediator_interventions": self.session.mediator_interventions,
            "token_usage": self.token_tracker.to_dict(),
        }

    def get_history(self):
        return self.session.history

    def mark_agreement(self):
        if self.session.status == NegotiationStatus.ONGOING:
            self.session.status = NegotiationStatus.AGREEMENT
            self.session.outcome_reason = "Agreement marked manually."
            self.session.token_usage = self._build_token_usage_model()

    def mark_breakdown(self):
        if self.session.status == NegotiationStatus.ONGOING:
            self.session.status = NegotiationStatus.BREAKDOWN
            self.session.outcome_reason = "Breakdown marked manually."
            self.session.token_usage = self._build_token_usage_model()