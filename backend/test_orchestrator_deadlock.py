"""
Live-integration tests for DeadlockDetector inside backend.orchestrator.

No real API calls: GeminiNegotiationLLM is replaced with a scripted stub
whose generate_move() returns canned offers (plus a small token_usage dict
so the existing Token Tracker path also runs). step() is driven directly.

Run:
    python backend/test_orchestrator_deadlock.py
"""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.orchestrator import Orchestrator  # noqa: E402
from backend.schemas import Agent, NegotiationSession, NegotiationStatus  # noqa: E402


class StubEngine:
    """Scripted stand-in for GeminiNegotiationLLM (no network)."""

    script = []

    def generate_move(self, agent=None, **kwargs):
        item = StubEngine.script.pop(0)
        result = {
            "action": item.get("action", "counteroffer"),
            "proposed_value": item.get("amount"),
            "secondary_terms": [],
            "message": "Stub move for testing.",
            "token_usage": {
                "input_tokens": 10,
                "output_tokens": 5,
                "total_tokens": 15,
                "is_estimated": False,
            },
        }
        return result


def make_session(max_rounds=10):
    buyer = Agent(
        agent_id="buyer",
        name="Buyer",
        role="Company buyer",
        goals=["Purchase at the lowest possible price."],
        constraints={
            "direction": "lower_is_better",
            "target_value": 80000.0,
            "limit_value": 100000.0,
            "unit": "INR",
        },
    )
    vendor = Agent(
        agent_id="vendor",
        name="Vendor",
        role="Supplier",
        goals=["Maximise selling price."],
        constraints={
            "direction": "higher_is_better",
            "target_value": 110000.0,
            "limit_value": 85000.0,
            "unit": "INR",
        },
    )
    return NegotiationSession(
        session_id="test-deadlock-integration",
        scenario_name="Vendor Pricing",
        agents=[buyer, vendor],
        max_rounds=max_rounds,
    )


def run_steps(orchestrator, count):
    for _ in range(count):
        if orchestrator.session.status != NegotiationStatus.ONGOING:
            break
        orchestrator.step()


def mediator_messages(orchestrator):
    return [m for m in orchestrator.session.history if m.decision == "mediator_suggestion"]


class TestOrchestratorDeadlockIntegration(unittest.TestCase):
    def test_stalled_negotiation_triggers_mediator_suggestion(self):
        # Buyer always 80, vendor always 120 -> gap never narrows.
        StubEngine.script = [{"amount": 80}, {"amount": 120}] * 4
        orchestrator = Orchestrator(make_session(max_rounds=10), deadlock_rounds=2)

        with patch("llm_engine.GeminiNegotiationLLM", StubEngine):
            # 3 full rounds = 6 steps. Detector feeds at rounds 1,2,3:
            # PROGRESSING, STALLED(1), RESOLUTION_SUGGESTED (threshold=2).
            run_steps(orchestrator, 6)

        suggestions = mediator_messages(orchestrator)
        self.assertEqual(len(suggestions), 1)
        # Midpoint of 80 and 120.
        self.assertEqual(suggestions[0].offer.amount, 100.0)
        # Counted exactly once (Mediator.intervene increments internally).
        self.assertEqual(orchestrator.session.mediator_interventions, 1)
        self.assertEqual(orchestrator.session.status, NegotiationStatus.ONGOING)
        # Token Tracker still recorded the stubbed LLM calls.
        self.assertEqual(orchestrator.token_tracker.get_total()["total_tokens"], 6 * 15)

    def test_progressing_negotiation_no_suggestion(self):
        # Offers converge by 10 each round -> always PROGRESSING.
        StubEngine.script = [
            {"amount": 80}, {"amount": 120},
            {"amount": 85}, {"amount": 115},
            {"amount": 90}, {"amount": 110},
            {"amount": 95}, {"amount": 105},
        ]
        orchestrator = Orchestrator(make_session(max_rounds=10), deadlock_rounds=2)

        with patch("llm_engine.GeminiNegotiationLLM", StubEngine):
            run_steps(orchestrator, 8)

        self.assertEqual(mediator_messages(orchestrator), [])
        self.assertEqual(orchestrator.session.mediator_interventions, 0)
        self.assertEqual(orchestrator.session.status, NegotiationStatus.ONGOING)

    def test_max_rounds_declares_breakdown(self):
        StubEngine.script = [{"amount": 80}, {"amount": 120}] * 4
        orchestrator = Orchestrator(make_session(max_rounds=2), deadlock_rounds=2)

        with patch("llm_engine.GeminiNegotiationLLM", StubEngine):
            run_steps(orchestrator, 10)

        self.assertEqual(orchestrator.session.status, NegotiationStatus.BREAKDOWN)
        self.assertIn("Maximum", orchestrator.session.outcome_reason)

    def test_agreement_no_deadlock_intervention(self):
        StubEngine.script = [
            {"amount": 80},
            {"action": "accept", "amount": None},
        ]
        orchestrator = Orchestrator(make_session(max_rounds=10), deadlock_rounds=2)

        with patch("llm_engine.GeminiNegotiationLLM", StubEngine):
            run_steps(orchestrator, 4)

        self.assertEqual(orchestrator.session.status, NegotiationStatus.AGREEMENT)
        self.assertEqual(mediator_messages(orchestrator), [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
