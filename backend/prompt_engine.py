import json
from .schemas import Agent, NegotiationSession

class PromptEngine:
    """Builds role-specific instructions and negotiation context for the LLM."""

    def build_messages(self, agent: Agent, session: NegotiationSession) -> list[dict]:
        history = [
            {
                "round": item.round_number,
                "sender_id": item.sender_id,
                "content": item.content,
                "offer": item.offer.model_dump() if item.offer else None,
                "decision": item.decision,
            }
            for item in session.history
        ]

        system_prompt = """
You are one participant in a multi-agent business negotiation.
Act only as the agent described in the user message. Be realistic, professional,
and consistent with your goals and constraints. Do not invent facts.
Return ONLY one valid JSON object with these keys:
{
  "sender_id": "agent id",
  "action": "offer | counteroffer | accept | reject | walk_away",
  "message": "short message to the other participants",
  "offer": {"amount": number or null, "terms": {}, "description": ""} or null,
  "rationale": "brief decision explanation, not hidden chain-of-thought"
}
For accept, reject, and walk_away, offer may be null. Do not include Markdown.
""".strip()

        user_context = {
            "scenario": session.scenario_name,
            "current_round": session.current_round,
            "max_rounds": session.max_rounds,
            "your_agent": agent.model_dump(),
            "other_agents": [
                a.model_dump() for a in session.agents if a.agent_id != agent.agent_id
            ],
            "negotiation_history": history,
            "instructions": [
                "Choose one valid action.",
                "Respect your constraints.",
                "If making an offer or counteroffer, include a numeric amount when relevant.",
                "Do not claim agreement unless accepting an existing proposal.",
            ],
        }
        return [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": json.dumps(user_context, ensure_ascii=False)},
        ]
