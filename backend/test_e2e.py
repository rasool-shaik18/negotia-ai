"""
End-to-End Integration Test Suite for Negotia AI.

Verifies:
1. Scenario presets & override schema integrity
2. Counteroffer Evaluator alignment with scenario targets/limits
3. Live E2E: Vendor Pricing Negotiation (Orchestrator + Gemini + Validator)
4. Live E2E: Job Offer Negotiation (Orchestrator + Gemini + Validator)
5. Live E2E: Project Budget Allocation (Orchestrator + Gemini + Validator)
6. Live E2E: No-ZOPA Breakdown & Hard Limit Protection

Run from the repository root:
    python -m backend.test_e2e
"""

import time

from backend.orchestrator import Orchestrator
from backend.scenarios import build_session, list_scenarios
from backend.schemas import Agent, NegotiationSession
from counteroffer_module.evaluator import ACCEPT, COUNTER, REJECT, evaluate_offer


def _assert_limits_respected(session: NegotiationSession) -> None:
    """Confirm no agent ever submitted an offer past its hard limit."""
    agents_by_id = {agent.agent_id: agent for agent in session.agents}
    for msg in session.history:
        if msg.sender_id == "MEDIATOR" or msg.offer is None or msg.offer.amount is None:
            continue
        constraints = agents_by_id[msg.sender_id].constraints
        amount = msg.offer.amount
        if "min_offer" in constraints:
            assert amount >= constraints["min_offer"], (
                f"{msg.sender_id} violated min_offer: {amount} < {constraints['min_offer']}"
            )
        if "max_offer" in constraints:
            assert amount <= constraints["max_offer"], (
                f"{msg.sender_id} violated max_offer: {amount} > {constraints['max_offer']}"
            )


def test_1_scenario_configs() -> None:
    presets = list_scenarios()
    ids = {p["id"] for p in presets}
    assert ids == {"vendor", "job", "budget"}, f"Unexpected presets: {ids}"

    for sid in ("vendor", "job", "budget"):
        session = build_session(sid, max_rounds=4)
        assert len(session.agents) == 3
        for agent in session.agents:
            c = agent.constraints
            assert c["direction"] in ("lower_is_better", "higher_is_better")
            assert c["target_value"] is not None and c["limit_value"] is not None
            assert c.get("unit")

    # Verify overrides update both limit_value and validator bound
    custom = build_session(
        "vendor",
        max_rounds=3,
        agent_overrides={"buyer": {"personality": "Aggressive", "limit_value": 92000}},
    )
    buyer = custom.agents[0]
    assert buyer.personality == "Aggressive"
    assert buyer.constraints["limit_value"] == 92000.0
    assert buyer.constraints["max_offer"] == 92000.0
    print("[PASS] 1. Scenario Configs & Overrides -> 3 presets validated")


def test_2_evaluator_alignment() -> None:
    session = build_session("vendor")
    buyer = session.agents[0].constraints
    vendor = session.agents[1].constraints

    # Buyer checks (target=80000, limit=100000)
    assert evaluate_offer("buyer", buyer["target_value"], buyer["limit_value"], 80000, 1, 6).decision == ACCEPT
    mid_buy = evaluate_offer("buyer", buyer["target_value"], buyer["limit_value"], 92000, 1, 6)
    assert mid_buy.decision == COUNTER and mid_buy.counteroffer <= 92000
    assert evaluate_offer("buyer", buyer["target_value"], buyer["limit_value"], 105000, 1, 6).decision == REJECT

    # Vendor checks (target=110000, limit=85000)
    assert evaluate_offer("seller", vendor["target_value"], vendor["limit_value"], 110000, 1, 6).decision == ACCEPT
    mid_sell = evaluate_offer("seller", vendor["target_value"], vendor["limit_value"], 95000, 1, 6)
    assert mid_sell.decision == COUNTER and mid_sell.counteroffer >= 95000
    assert evaluate_offer("seller", vendor["target_value"], vendor["limit_value"], 80000, 1, 6).decision == REJECT

    print("[PASS] 2. Counteroffer Evaluator Alignment -> ACCEPT / COUNTER / REJECT verified")


def _run_live_scenario(test_num: int, scenario_id: str, max_rounds: int = 3) -> None:
    start = time.perf_counter()
    session = build_session(scenario_id, max_rounds=max_rounds)
    orchestrator = Orchestrator(session)
    summary = orchestrator.run()
    elapsed = round(time.perf_counter() - start, 1)

    assert summary["status"] in ("agreement", "breakdown"), f"Invalid status: {summary}"
    assert summary["message_count"] >= 2, "Expected at least 2 negotiation turns."
    _assert_limits_respected(session)

    print(
        f"[PASS] {test_num}. Live E2E ({session.scenario_name}) -> "
        f"{summary['status'].upper()} in {summary['message_count']} msgs "
        f"({elapsed}s) | {summary['outcome_reason']}"
    )


def test_6_no_zopa_breakdown() -> None:
    """Buyer max (60,000) < Vendor min (95,000): must NEVER reach false agreement."""
    start = time.perf_counter()
    session = NegotiationSession(
        session_id="e2e-no-zopa",
        scenario_name="Impossible Vendor Deal (No ZOPA)",
        max_rounds=2,
        agents=[
            Agent(
                agent_id="buyer",
                name="Strict Buyer",
                role="Procurement Buyer",
                goals=["Buy equipment for 50,000 INR. Strictly walk away above 60,000 INR."],
                personality="Aggressive",
                constraints={
                    "direction": "lower_is_better",
                    "target_value": 50000.0,
                    "limit_value": 60000.0,
                    "max_offer": 60000.0,
                    "unit": "INR",
                },
            ),
            Agent(
                agent_id="vendor",
                name="Strict Vendor",
                role="Equipment Supplier",
                goals=["Sell equipment for 110,000 INR. Strictly walk away below 95,000 INR."],
                personality="Aggressive",
                constraints={
                    "direction": "higher_is_better",
                    "target_value": 110000.0,
                    "limit_value": 95000.0,
                    "min_offer": 95000.0,
                    "unit": "INR",
                },
            ),
        ],
    )
    summary = Orchestrator(session).run()
    elapsed = round(time.perf_counter() - start, 1)

    assert summary["status"] == "breakdown", f"No-ZOPA deal should not agree: {summary}"
    _assert_limits_respected(session)
    print(
        f"[PASS] 6. Live E2E (No-ZOPA Breakdown) -> "
        f"{summary['status'].upper()} in {summary['message_count']} msgs "
        f"({elapsed}s) | {summary['outcome_reason']}"
    )


def run_all() -> None:
    print("Running Negotia AI End-to-End Integration Suite...\n")
    test_1_scenario_configs()
    test_2_evaluator_alignment()
    _run_live_scenario(3, "vendor", max_rounds=3)
    _run_live_scenario(4, "job", max_rounds=3)
    _run_live_scenario(5, "budget", max_rounds=3)
    test_6_no_zopa_breakdown()
    print("\nALL 6 END-TO-END INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    run_all()