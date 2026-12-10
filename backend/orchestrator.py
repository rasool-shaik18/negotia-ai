
from .schemas import (
    NegotiationSession,
    Message,
    NegotiationStatus,
    MoveAction,
    NegotiationMove,
)
from .prompt_engine import PromptEngine
from .validator import MoveValidator
from .mediator import Mediator
from .database import save_session
from .token_tracker import TokenTracker


class Orchestrator:
    """Coordinates negotiation turns, Gemini calls, validation and outcomes."""

    def __init__(
        self,
        session: NegotiationSession,
        llm_engine=None,
        max_retries: int = 2,
        deadlock_rounds: int = 2,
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

                # Track token usage from LLM result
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
                    "rationale": "",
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
            )
        )

    def _check_deadlock(self):
        if self.session.current_round > self.session.max_rounds:
            self.session.status = NegotiationStatus.BREAKDOWN
            self.session.outcome_reason = "Maximum negotiation rounds reached."
            return True

        recent = self.session.history[
            -max(2, len(self.session.agents)):
        ]

        offers = [
            m.offer.amount
            for m in recent
            if m.offer and m.offer.amount is not None
        ]

        if len(offers) >= 2 and len(set(offers)) == 1:
            self._stagnant_rounds += 1
        else:
            self._stagnant_rounds = 0

        if self._stagnant_rounds >= self.deadlock_rounds:
            suggested = self.mediator.intervene(self.session)

            if suggested:
                self.session.history.append(
                    Message(
                        sender_id="MEDIATOR",
                        content=f"Mediator suggests {suggested.amount:.2f}.",
                        round_number=self.session.current_round,
                        offer=suggested,
                        decision="mediator_suggestion",
                    )
                )
                self.session.mediator_interventions += 1
                self._stagnant_rounds = 0
                return True

            self.session.status = NegotiationStatus.BREAKDOWN
            self.session.outcome_reason = (
                "Deadlock detected; no compromise could be calculated."
            )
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

        # Sync token usage to session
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

        # Sync token usage to session before returning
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
