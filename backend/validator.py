from pydantic import ValidationError
from .schemas import Agent, NegotiationMove, MoveAction
class MoveValidator:
    """Validates response shape, speaker identity, and numeric offer limits."""

    def validate(self, raw_move: dict, agent: Agent) -> NegotiationMove:
        move = NegotiationMove.model_validate(raw_move)

        if move.sender_id != agent.agent_id:
            raise ValueError("LLM response sender_id does not match the active agent.")

        if move.action in (MoveAction.OFFER, MoveAction.COUNTEROFFER):
            if move.offer is None:
                raise ValueError("An offer/counteroffer must include an offer object.")
            amount = move.offer.amount
            if amount is None:
                raise ValueError("An offer/counteroffer must include a numeric amount.")

            limits = agent.constraints
            minimum = limits.get("min_offer")
            maximum = limits.get("max_offer")
            if minimum is not None and amount < float(minimum):
                raise ValueError(f"Offer {amount} is below this agent's min_offer ({minimum}).")
            if maximum is not None and amount > float(maximum):
                raise ValueError(f"Offer {amount} exceeds this agent's max_offer ({maximum}).")

        elif move.action == MoveAction.ACCEPT and move.offer is not None:
            raise ValueError("An accept action should not contain a new offer.")

        return move
