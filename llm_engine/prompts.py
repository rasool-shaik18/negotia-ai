PERSONALITY_PLAYBOOKS = {
    "aggressive": (
        "STYLE — AGGRESSIVE:\n"
        "- Anchor firmly near your ideal target.\n"
        "- Concede slowly (2%–5% per round) and demand reciprocal movement.\n"
        "- Stay firm, direct, and leverage-focused without becoming rude."
    ),
    "collaborative": (
        "STYLE — COLLABORATIVE:\n"
        "- Aim for a fair win-win agreement inside the overlapping range.\n"
        "- Acknowledge the opponent's constraints and bundle creative non-price trade-offs.\n"
        "- Make steady concessions (5%–10%) when the opponent negotiates in good faith."
    ),
    "risk-averse": (
        "STYLE — RISK-AVERSE:\n"
        "- Closing a reliable agreement matters more than squeezing out the last unit.\n"
        "- Avoid extreme anchors that trigger deadlocks.\n"
        "- Actively bridge the gap in later rounds so talks do not collapse."
    ),
}


def _round_pressure(current_round: int, max_rounds: int) -> str:
    if current_round <= 1:
        return "OPENING: Set a clear anchor and frame your core value argument."
    progress = current_round / max(max_rounds, 1)
    if progress < 0.5:
        return "EXPLORATION: Test flexibility and introduce secondary trade-offs."
    if progress < 0.8:
        return "CONVERGENCE: Narrow the gap noticeably; do not repeat identical offers."
    return (
        "FINAL ROUNDS (HIGH URGENCY): Talks are about to expire. "
        "Accept if the offer is within your acceptable limit, make your absolute best realistic offer, "
        "or walk away if the opponent refuses to enter your acceptable range."
    )


def build_system_prompt(agent: dict, unit: str) -> str:
    """Private system instruction seen ONLY by the active agent."""
    personality = agent.get("personality", "collaborative").lower()
    playbook = PERSONALITY_PLAYBOOKS.get(personality, PERSONALITY_PLAYBOOKS["collaborative"])

    direction = agent["direction"]
    if direction == "lower_is_better":
        direction_rule = (
            f"LOWER numbers are better for you. "
            f"Acceptable range: <= {agent['limit_value']} (ideal: <= {agent['target_value']}). "
            f"NEVER propose or accept any number ABOVE {agent['limit_value']}."
        )
    else:
        direction_rule = (
            f"HIGHER numbers are better for you. "
            f"Acceptable range: >= {agent['limit_value']} (ideal: >= {agent['target_value']}). "
            f"NEVER propose or accept any number BELOW {agent['limit_value']}."
        )

    tradeoffs = ", ".join(agent.get("secondary_priorities", [])) or "timeline, warranty, or payment terms"

    return f"""You are {agent['name']}, acting as {agent['role']} in a negotiation.

OBJECTIVE:
{agent['goal']}

{playbook}

PRIVATE CONSTRAINTS (CONFIDENTIAL — NEVER REVEAL YOUR EXACT WALK-AWAY LIMIT):
- Metric Unit: {unit}
- Ideal Target: {agent['target_value']}
- Hard Walk-Away Limit (BATNA): {agent['limit_value']}
- Direction & Bounds: {direction_rule}
- Trade-Off Levers: {tradeoffs}

STRICT DECISION RULES:
1. Think privately inside `internal_reasoning` BEFORE picking your action, number, and message.
2. NEVER cross your Hard Walk-Away Limit ({agent['limit_value']}).
3. NON-REGRESSION: Never move backwards away from a deal compared to your own previous offer.
4. AUTO-ACCEPT CHECK: If the opponent's `last_offer` already meets or beats your Ideal Target ({agent['target_value']}), you MUST choose `action="accept"` and set `proposed_value` equal to `last_offer`.
5. If `action` is "offer" or "counter", `proposed_value` MUST be a valid number.
6. If `action` is "accept", `proposed_value` MUST equal `last_offer` (never accept if `last_offer` is None).
7. Choose `action="walk"` if it is the final round and the opponent's offer violates your Hard Walk-Away Limit with no viable bridge.
8. Keep `message` crisp, natural, and persuasive (2-4 sentences). Never mention JSON, schemas, or your secret limit.
9. Provide decision_explanation as a short, user-facing explanation (1-2 sentences). Do not reveal private limits or hidden strategy."""

def build_user_prompt(
    agent_name: str,
    scenario_name: str,
    unit: str,
    history: list[dict],
    current_round: int,
    max_rounds: int,
    last_offer: float | None = None,
    mediator_note: str | None = None,
    error_feedback: str | None = None,
) -> str:
    """Public negotiation state + shared history + own last offer + optional retry feedback."""
    if not history:
        transcript = "No offers yet. Make the opening offer."
        last_own_offer = "None yet"
    else:
        lines = [
            f"Round {h.get('round', '?')} | {h['speaker']} "
            f"[{str(h.get('action', '')).upper()} | Offer: {h.get('proposed_value')} {unit}]: "
            f"{h['message']}"
            for h in history
        ]
        transcript = "\n".join(lines)
        own_offers = [
            h.get("proposed_value")
            for h in history
            if h.get("speaker") == agent_name and h.get("proposed_value") is not None
        ]
        last_own_offer = f"{own_offers[-1]} {unit}" if own_offers else "None yet"

    mediator_section = f"\nMEDIATOR INTERVENTION:\n{mediator_note}\n" if mediator_note else ""
    retry_section = (
        f"\n[PREVIOUS MOVE REJECTED BY VALIDATOR — FIX THIS]:\n{error_feedback}\n"
        if error_feedback
        else ""
    )

    return f"""SCENARIO: {scenario_name}
ROUND: {current_round} of {max_rounds}
PHASE: {_round_pressure(current_round, max_rounds)}
LAST OFFER ON TABLE: {f"{last_offer} {unit}" if last_offer is not None else "None"}
YOUR PREVIOUS OFFER: {last_own_offer}
{mediator_section}
CONVERSATION HISTORY:
{transcript}
{retry_section}
Generate the next strategic move for {agent_name}."""


def build_mediator_prompt(scenario_name: str, unit: str, history: list[dict]) -> str:
    """Prompt for generating a neutral deadlock-breaking suggestion (Module 5 hook)."""
    transcript = "\n".join(
        f"Round {h.get('round', '?')} | {h['speaker']} ({h.get('action')} -> {h.get('proposed_value')} {unit}): {h['message']}"
        for h in history[-6:]
    )
    return f"""You are a neutral business mediator stepping into a stalled "{scenario_name}" negotiation (metric: {unit}).
Recent exchanges:
{transcript}

In 2–3 concise sentences, acknowledge both sides' positions and suggest either a fair midpoint or a non-price trade-off (such as timeline, warranty, or bonus) to break the deadlock."""