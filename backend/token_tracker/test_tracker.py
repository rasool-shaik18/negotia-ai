"""Automated tests for the Token Usage Tracker.

Run this file directly:

    py backend/test_token_tracker.py

Uses only the Python standard library (unittest) - no extra installs needed.
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tracker import TokenTracker


class TestTokenTrackerBasics(unittest.TestCase):
    """Basic functionality tests."""

    def test_tracker_creation(self):
        tracker = TokenTracker()
        self.assertEqual(tracker.get_turn_count(), 0)
        total = tracker.get_total()
        self.assertEqual(total["total_tokens"], 0)
        self.assertEqual(total["input_tokens"], 0)
        self.assertEqual(total["output_tokens"], 0)

    def test_track_single_turn(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50)
        self.assertEqual(tracker.get_turn_count(), 1)
        total = tracker.get_total()
        self.assertEqual(total["total_tokens"], 150)
        self.assertEqual(total["input_tokens"], 100)
        self.assertEqual(total["output_tokens"], 50)

    def test_track_multiple_turns(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50)
        tracker.track_turn(2, "agent_move", 120, 60)
        tracker.track_turn(3, "mediator_hint", 80, 40)
        total = tracker.get_total()
        self.assertEqual(total["total_tokens"], 450)
        self.assertEqual(total["input_tokens"], 300)
        self.assertEqual(total["output_tokens"], 150)

    def test_per_turn_breakdown(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50)
        tracker.track_turn(2, "agent_move", 120, 60)
        turns = tracker.get_per_turn()
        self.assertEqual(len(turns), 2)
        self.assertEqual(turns[0]["turn"], 1)
        self.assertEqual(turns[0]["input_tokens"], 100)
        self.assertEqual(turns[0]["output_tokens"], 50)
        self.assertEqual(turns[0]["total_tokens"], 150)
        self.assertEqual(turns[0]["call_type"], "agent_move")
        self.assertEqual(turns[1]["turn"], 2)
        self.assertEqual(turns[1]["total_tokens"], 180)

    def test_to_dict(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50)
        data = tracker.to_dict()
        self.assertIn("total_tokens", data)
        self.assertIn("input_tokens", data)
        self.assertIn("output_tokens", data)
        self.assertIn("turns", data)
        self.assertEqual(len(data["turns"]), 1)


class TestActualVsEstimated(unittest.TestCase):
    """Tests for actual vs estimated token tracking."""

    def test_actual_tokens_tracked_separately(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50, is_estimated=False)
        total = tracker.get_total()
        self.assertEqual(total["actual_total_tokens"], 150)
        self.assertEqual(total["actual_input_tokens"], 100)
        self.assertEqual(total["actual_output_tokens"], 50)
        self.assertEqual(total["estimated_total_tokens"], 0)

    def test_estimated_tokens_tracked_separately(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50, is_estimated=True)
        total = tracker.get_total()
        self.assertEqual(total["estimated_total_tokens"], 150)
        self.assertEqual(total["estimated_input_tokens"], 100)
        self.assertEqual(total["estimated_output_tokens"], 50)
        self.assertEqual(total["actual_total_tokens"], 0)

    def test_mixed_actual_and_estimated(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50, is_estimated=False)
        tracker.track_turn(2, "agent_move", 80, 40, is_estimated=True)
        total = tracker.get_total()
        self.assertEqual(total["total_tokens"], 270)  # 150 + 120
        self.assertEqual(total["actual_total_tokens"], 150)
        self.assertEqual(total["estimated_total_tokens"], 120)

    def test_is_estimated_flag_in_per_turn(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50, is_estimated=False)
        tracker.track_turn(2, "agent_move", 80, 40, is_estimated=True)
        turns = tracker.get_per_turn()
        self.assertFalse(turns[0]["is_estimated"])
        self.assertTrue(turns[1]["is_estimated"])

    def test_get_actual_turns(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50, is_estimated=False)
        tracker.track_turn(2, "agent_move", 80, 40, is_estimated=True)
        actual = tracker.get_actual_turns()
        self.assertEqual(len(actual), 1)
        self.assertEqual(actual[0]["turn"], 1)

    def test_get_estimated_turns(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50, is_estimated=False)
        tracker.track_turn(2, "agent_move", 80, 40, is_estimated=True)
        estimated = tracker.get_estimated_turns()
        self.assertEqual(len(estimated), 1)
        self.assertEqual(estimated[0]["turn"], 2)


class TestTokenTrackerReset(unittest.TestCase):
    """Tests for reset functionality."""

    def test_reset_clears_all(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50)
        tracker.track_turn(2, "agent_move", 120, 60)
        tracker.reset()
        self.assertEqual(tracker.get_turn_count(), 0)
        total = tracker.get_total()
        self.assertEqual(total["total_tokens"], 0)
        self.assertEqual(total["input_tokens"], 0)
        self.assertEqual(total["output_tokens"], 0)
        self.assertEqual(total["actual_total_tokens"], 0)
        self.assertEqual(total["estimated_total_tokens"], 0)

    def test_reset_then_track_again(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50)
        tracker.reset()
        tracker.track_turn(1, "agent_move", 200, 100)
        total = tracker.get_total()
        self.assertEqual(total["total_tokens"], 300)
        self.assertEqual(tracker.get_turn_count(), 1)


class TestTokenTrackerValidation(unittest.TestCase):
    """Input validation tests."""

    def test_negative_input_tokens_raises(self):
        tracker = TokenTracker()
        with self.assertRaises(ValueError):
            tracker.track_turn(1, "agent_move", -1, 50)

    def test_negative_output_tokens_raises(self):
        tracker = TokenTracker()
        with self.assertRaises(ValueError):
            tracker.track_turn(1, "agent_move", 100, -5)

    def test_zero_tokens_allowed(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 0, 0)
        total = tracker.get_total()
        self.assertEqual(total["total_tokens"], 0)

    def test_mediator_hint_call_type(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "mediator_hint", 50, 25)
        turns = tracker.get_per_turn()
        self.assertEqual(turns[0]["call_type"], "mediator_hint")


class TestMediatorHintTokenUsage(unittest.TestCase):
    """Tests for mediator hint token tracking (LLM call)."""

    def test_mediator_hint_with_actual_tokens(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50, is_estimated=False)
        tracker.track_turn(1, "mediator_hint", 80, 40, is_estimated=False)
        total = tracker.get_total()
        self.assertEqual(total["actual_total_tokens"], 270)
        self.assertEqual(total["total_tokens"], 270)

    def test_mediator_hint_with_estimated_tokens(self):
        tracker = TokenTracker()
        tracker.track_turn(1, "agent_move", 100, 50, is_estimated=True)
        tracker.track_turn(1, "mediator_hint", 80, 40, is_estimated=True)
        total = tracker.get_total()
        self.assertEqual(total["estimated_total_tokens"], 270)
        self.assertEqual(total["total_tokens"], 270)


if __name__ == "__main__":
    unittest.main(verbosity=2)
