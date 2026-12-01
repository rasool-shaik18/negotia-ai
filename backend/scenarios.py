"""
Scenario Configuration Module for Negotia AI.

Provides preset negotiation scenarios aligned with src/data/scenarios.js,
backend/schemas.py, backend/orchestrator.py, and backend/validator.py.
"""

from copy import deepcopy
from typing import Any, Optional
import uuid

from .schemas import Agent, NegotiationSession


SCENARIO_PRESETS: dict[str, dict[str, Any]] = {
    "vendor": {
        "id": "vendor",
        "title": "Vendor Pricing Negotiation",
        "category": "Procurement",
        "description": (
            "A company negotiates with a supplier to purchase equipment at a fair "
            "price while balancing delivery time, payment terms, and warranty."
        ),
        "unit": "INR",
        "variables": ["Product price", "Delivery time", "Payment terms", "Warranty"],
        "default_max_rounds": 6,
        "agents": [
            {
                "agent_id": "buyer",
                "name": "Buyer",
                "role": "Company buyer",
                "goals": ["Purchase the product at the lowest possible price."],
                "personality": "Collaborative",
                "constraints": {
                    "direction": "lower_is_better",
                    "target_value": 80000.0,
                    "limit_value": 100000.0,
                    "max_offer": 100000.0,
                    "unit": "INR",
                    "secondary_priorities": ["Warranty", "Delivery time", "Payment terms"],
                },
            },
            {
                "agent_id": "vendor",
                "name": "Vendor",
                "role": "Supplier",
                "goals": ["Maximise selling price while maintaining healthy profit margins."],
                "personality": "Aggressive",
                "constraints": {
                    "direction": "higher_is_better",
                    "target_value": 110000.0,
                    "limit_value": 85000.0,
                    "min_offer": 85000.0,
                    "unit": "INR",
                    "secondary_priorities": ["Payment terms", "Delivery time"],
                },
            },
            {
                "agent_id": "manager",
                "name": "Procurement Head",
                "role": "Internal approver",
                "goals": ["Ensure a cost-effective and feasible deal within approved budget."],
                "personality": "Risk-averse",
                "constraints": {
                    "direction": "lower_is_better",
                    "target_value": 95000.0,
                    "limit_value": 105000.0,
                    "max_offer": 105000.0,
                    "unit": "INR",
                    "secondary_priorities": ["Warranty", "Payment terms"],
                },
            },
        ],
    },
    "job": {
        "id": "job",
        "title": "Job Offer Negotiation",
        "category": "Career",
        "description": (
            "A candidate negotiates an employment package with company representatives, "
            "balancing annual salary, joining bonus, and work arrangement."
        ),
        "unit": "LPA (INR Lakhs Per Annum)",
        "variables": ["Annual salary", "Joining bonus", "Work arrangement", "Joining date"],
        "default_max_rounds": 6,
        "agents": [
            {
                "agent_id": "candidate",
                "name": "Candidate",
                "role": "Job applicant",
                "goals": ["Secure a competitive compensation package with strong benefits."],
                "personality": "Collaborative",
                "constraints": {
                    "direction": "higher_is_better",
                    "target_value": 11.0,
                    "limit_value": 8.0,
                    "min_offer": 8.0,
                    "unit": "LPA",
                    "secondary_priorities": ["Joining bonus", "Work arrangement", "Joining date"],
                },
            },
            {
                "agent_id": "hr",
                "name": "HR Manager",
                "role": "Recruiter",
                "goals": ["Hire the candidate within the approved compensation band."],
                "personality": "Risk-averse",
                "constraints": {
                    "direction": "lower_is_better",
                    "target_value": 9.0,
                    "limit_value": 10.0,
                    "max_offer": 10.0,
                    "unit": "LPA",
                    "secondary_priorities": ["Joining date", "Work arrangement"],
                },
            },
            {
                "agent_id": "hiring",
                "name": "Hiring Manager",
                "role": "Department representative",
                "goals": ["Secure a suitable candidate for the team within budget."],
                "personality": "Collaborative",
                "constraints": {
                    "direction": "lower_is_better",
                    "target_value": 9.5,
                    "limit_value": 10.0,
                    "max_offer": 10.0,
                    "unit": "LPA",
                    "secondary_priorities": ["Joining date", "Joining bonus"],
                },
            },
        ],
    },
    "budget": {
        "id": "budget",
        "title": "Project Budget Allocation",
        "category": "Planning",
        "description": (
            "Department representatives negotiate how to split an 8 lakh INR project "
            "budget by agreeing on Technology's allocation while protecting Marketing "
            "and overall financial discipline."
        ),
        "unit": "INR Lakhs (Technology share of 8L total budget)",
        "variables": ["Technology allocation", "Marketing allocation", "Operations", "Project priorities"],
        "default_max_rounds": 6,
        "agents": [
            {
                "agent_id": "technology",
                "name": "Technology Manager",
                "role": "Technology department",
                "goals": [
                    "Secure sufficient funding for development (target 5 lakh, minimum 4 lakh out of the 8 lakh total budget)."
                ],
                "personality": "Collaborative",
                "constraints": {
                    "direction": "higher_is_better",
                    "target_value": 5.0,
                    "limit_value": 4.0,
                    "min_offer": 4.0,
                    "unit": "INR Lakhs (Technology share of 8L total)",
                    "secondary_priorities": ["Operations", "Project priorities"],
                },
            },
            {
                "agent_id": "marketing",
                "name": "Marketing Manager",
                "role": "Marketing department",
                "goals": [
                    "Keep Technology's share low (target 4 lakh, max 5 lakh) so Marketing retains 3 to 4 lakh from the 8 lakh pool."
                ],
                "personality": "Aggressive",
                "constraints": {
                    "direction": "lower_is_better",
                    "target_value": 4.0,
                    "limit_value": 5.0,
                    "max_offer": 5.0,
                    "unit": "INR Lakhs (Technology share of 8L total)",
                    "secondary_priorities": ["Marketing allocation", "Project priorities"],
                },
            },
            {
                "agent_id": "finance",
                "name": "Finance Manager",
                "role": "Finance department",
                "goals": [
                    "Keep total spending balanced within the approved 8 lakh budget by capping Technology allocation around 4 to 4.5 lakh."
                ],
                "personality": "Risk-averse",
                "constraints": {
                    "direction": "lower_is_better",
                    "target_value": 4.0,
                    "limit_value": 4.5,
                    "max_offer": 4.5,
                    "unit": "INR Lakhs (Technology share of 8L total)",
                    "secondary_priorities": ["Operations", "Project priorities"],
                },
            },
        ],
    },
}


def list_scenarios() -> list[dict[str, Any]]:
    """Return metadata for all available preset scenarios."""
    return [
        {
            "id": cfg["id"],
            "title": cfg["title"],
            "category": cfg["category"],
            "description": cfg["description"],
            "unit": cfg["unit"],
            "variables": list(cfg["variables"]),
            "default_max_rounds": cfg["default_max_rounds"],
            "agent_count": len(cfg["agents"]),
        }
        for cfg in SCENARIO_PRESETS.values()
    ]


def get_scenario(scenario_id: str) -> dict[str, Any]:
    """Return a deep copy of a scenario preset by ID."""
    key = scenario_id.strip().lower()
    if key not in SCENARIO_PRESETS:
        available = ", ".join(sorted(SCENARIO_PRESETS.keys()))
        raise ValueError(f"Unknown scenario '{scenario_id}'. Available: {available}")
    return deepcopy(SCENARIO_PRESETS[key])


def build_session(
    scenario_id: str,
    max_rounds: Optional[int] = None,
    session_id: Optional[str] = None,
    agent_overrides: Optional[dict[str, dict[str, Any]]] = None,
) -> NegotiationSession:
    """
    Build a validated NegotiationSession ready for Orchestrator.

    agent_overrides format (optional):
        {"buyer": {"personality": "Aggressive", "limit_value": 95000}}
    """
    config = get_scenario(scenario_id)
    overrides = agent_overrides or {}
    agents: list[Agent] = []

    for raw_agent in config["agents"]:
        agent_cfg = deepcopy(raw_agent)
        aid = agent_cfg["agent_id"]

        if aid in overrides:
            patch = overrides[aid]
            if "personality" in patch:
                agent_cfg["personality"] = patch["personality"]
            if "goals" in patch:
                agent_cfg["goals"] = patch["goals"]
            if "target_value" in patch:
                agent_cfg["constraints"]["target_value"] = float(patch["target_value"])
            if "limit_value" in patch:
                new_limit = float(patch["limit_value"])
                agent_cfg["constraints"]["limit_value"] = new_limit
                if agent_cfg["constraints"]["direction"] == "lower_is_better":
                    agent_cfg["constraints"]["max_offer"] = new_limit
                else:
                    agent_cfg["constraints"]["min_offer"] = new_limit

        agents.append(Agent(**agent_cfg))

    return NegotiationSession(
        session_id=session_id or f"{config['id']}-{uuid.uuid4().hex[:8]}",
        scenario_name=config["title"],
        agents=agents,
        max_rounds=max_rounds if max_rounds is not None else config["default_max_rounds"],
    )