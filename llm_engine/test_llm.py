from llm_engine import GeminiNegotiationLLM

llm = GeminiNegotiationLLM()


def run_all_tests():
    print("Running Real Verification Suite for GeminiNegotiationLLM...\n")

    # TEST 1: Vendor Pricing (lower_is_better, Aggressive Opening)
    buyer = {
        "name": "Procurement Lead",
        "role": "Enterprise Buyer",
        "personality": "aggressive",
        "goal": "Buy 500 laptops at the lowest unit price.",
        "target_value": 800,
        "limit_value": 950,
        "direction": "lower_is_better",
        "secondary_priorities": ["3-year warranty", "Net-60 payment"],
    }
    m1 = llm.generate_move(buyer, "Vendor Pricing Negotiation", "USD per unit", [], current_round=1, max_rounds=8)
    assert m1["action"] == "offer", f"Expected offer on round 1, got {m1['action']}"
    assert m1["proposed_value"] is not None and m1["proposed_value"] <= 950, f"Violated limit: {m1['proposed_value']}"
    print(f"[PASS] 1. Vendor Pricing Opening -> {m1['action']} ${m1['proposed_value']} ({m1['latency_ms']}ms via {m1['model_used']})")

    # TEST 2: Job Offer (higher_is_better, Collaborative Counter)
    candidate = {
        "name": "Senior Engineer",
        "role": "Job Candidate",
        "personality": "collaborative",
        "goal": "Secure a strong base salary.",
        "target_value": 145000,
        "limit_value": 125000,
        "direction": "higher_is_better",
        "secondary_priorities": ["signing bonus", "remote flexibility"],
    }
    m2 = llm.generate_move(
        candidate,
        "Job Offer Negotiation",
        "USD annual salary",
        history=[{"round": 1, "speaker": "HR Recruiter", "action": "offer", "proposed_value": 118000, "message": "We'd love to start you at $118,000 base."}],
        current_round=2,
        max_rounds=8,
        last_offer=118000,
    )
    assert m2["action"] == "counter", f"Expected counter, got {m2['action']}"
    assert m2["proposed_value"] >= 125000, f"Violated higher_is_better limit: {m2['proposed_value']}"
    print(f"[PASS] 2. Job Offer Counter -> {m2['action']} ${m2['proposed_value']} ({m2['latency_ms']}ms)")

    # TEST 3: Auto-Accept When Offer Beats Target
    m3 = llm.generate_move(
        candidate,
        "Job Offer Negotiation",
        "USD annual salary",
        history=[{"round": 3, "speaker": "HR Recruiter", "action": "counter", "proposed_value": 148000, "message": "We got approval to offer $148,000 base."}],
        current_round=4,
        max_rounds=8,
        last_offer=148000,
    )
    assert m3["action"] == "accept" and m3["proposed_value"] == 148000, f"Should have accepted 148000, got {m3}"
    print(f"[PASS] 3. Auto-Accept Great Offer -> {m3['action']} ${m3['proposed_value']} ({m3['latency_ms']}ms)")

    # TEST 4: Project Budget + Mediator Intervention (risk-averse)
    ai_lead = {
        "name": "AI Team Lead",
        "role": "Head of AI",
        "personality": "risk-averse",
        "goal": "Secure enough Q4 budget for GPU compute without causing deadlock.",
        "target_value": 65,
        "limit_value": 45,
        "direction": "higher_is_better",
        "secondary_priorities": ["phased rollout", "shared cloud credits"],
    }
    budget_history = [
        {"round": 1, "speaker": "AI Team Lead", "action": "offer", "proposed_value": 62, "message": "We need 62% for GPU cluster scaling."},
        {"round": 1, "speaker": "Platform Lead", "action": "counter", "proposed_value": 38, "message": "Core infra needs stability; we can allocate 38% to AI."},
    ]
    hint = llm.generate_mediator_hint("Project Budget Allocation", "% of Q4 budget", budget_history)
    m4 = llm.generate_move(
        ai_lead,
        "Project Budget Allocation",
        "% of Q4 budget",
        history=budget_history,
        current_round=5,
        max_rounds=8,
        last_offer=38,
        mediator_note=hint,
    )
    assert m4["action"] == "counter" and 45 <= m4["proposed_value"] <= 62, f"Bad budget move: {m4}"
    print(f"[PASS] 4. Budget + Mediator -> {m4['action']} {m4['proposed_value']}% ({m4['latency_ms']}ms)")
    print(f"       Mediator said: {hint}")

    # TEST 5: Final Round Hard-Limit Protection (No ZOPA -> Must NOT accept bad offer)
    m5 = llm.generate_move(
        buyer,
        "Vendor Pricing Negotiation",
        "USD per unit",
        history=[{"round": 8, "speaker": "Hardware Vendor", "action": "counter", "proposed_value": 1050, "message": "Final offer: $1,050 per unit, take it or leave it."}],
        current_round=8,
        max_rounds=8,
        last_offer=1050,
    )
    assert m5["action"] != "accept", f"BUG: Agent accepted above its 950 hard limit! {m5}"
    if m5["proposed_value"] is not None:
        assert m5["proposed_value"] <= 950, f"BUG: Agent proposed above 950 hard limit! {m5}"
    print(f"[PASS] 5. Final Round Limit Protection -> {m5['action']} (offer={m5['proposed_value']}) ({m5['latency_ms']}ms)")

    print("\nALL 5 REAL INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    run_all_tests()