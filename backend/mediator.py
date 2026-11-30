from .schemas import NegotiationSession, Offer

class Mediator:
    """Basic mediator: proposes the midpoint of the latest numeric offers."""

    def intervene(self, session: NegotiationSession) -> Offer | None:
        latest = []
        seen = set()
        for message in reversed(session.history):
            if message.sender_id not in seen and message.offer and message.offer.amount is not None:
                latest.append(message.offer.amount)
                seen.add(message.sender_id)
        if len(latest) < 2:
            return None
        midpoint = sum(latest[:2]) / 2
        session.mediator_interventions += 1
        return Offer(
            amount=round(midpoint, 2),
            description="Mediator's suggested midpoint",
            terms={"mediator_suggestion": True},
        )
