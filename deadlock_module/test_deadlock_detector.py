"""
Automated tests for the Deadlock Detection Module.

Run this file directly to see a clear pass/fail summary:

    py counteroffer_module/deadlock_module/test_deadlock_detector.py

Uses only the Python standard library (unittest) - no extra installs needed.
"""

import os
import sys
import unittest

# Make sure the test file can import deadlock_detector.py from the same folder,
# no matter which directory the tests are launched from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from deadlock_detector import (  # noqa: E402
    BREAKDOWN,
    DEADLOCK_DETECTED,
    DeadlockDetector,
    DeadlockResult,
    PROGRESSING,
    RESOLUTION_SUGGESTED,
    STALLED,
    check_deadlock_simple,
)


class TestDeadlockDetectorBasics(unittest.TestCase):
    """Basic functionality tests."""

    def test_detector_creation_with_defaults(self):
        detector = DeadlockDetector()
        self.assertEqual(detector.stall_threshold, 3)
        self.assertEqual(detector.min_progress, 1.0)
        self.assertEqual(detector.max_rounds, 20)

    def test_detector_creation_with_custom_params(self):
        detector = DeadlockDetector(stall_threshold=5, min_progress=2.5, max_rounds=15)
        self.assertEqual(detector.stall_threshold, 5)
        self.assertEqual(detector.min_progress, 2.5)
        self.assertEqual(detector.max_rounds, 15)

    def test_invalid_stall_threshold_raises(self):
        with self.assertRaises(ValueError):
            DeadlockDetector(stall_threshold=0)
        with self.assertRaises(ValueError):
            DeadlockDetector(stall_threshold=-1)
        with self.assertRaises(ValueError):
            DeadlockDetector(stall_threshold=1.5)

    def test_invalid_min_progress_raises(self):
        with self.assertRaises(ValueError):
            DeadlockDetector(min_progress=-1)
        with self.assertRaises(ValueError):
            DeadlockDetector(min_progress="1.0")

    def test_invalid_max_rounds_raises(self):
        with self.assertRaises(ValueError):
            DeadlockDetector(max_rounds=0)
        with self.assertRaises(ValueError):
            DeadlockDetector(max_rounds=-1)


class TestNormalProgress(unittest.TestCase):
    """Tests for normal progressing negotiations."""

    def test_first_round_always_progressing(self):
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0)
        result = detector.check_deadlock(1, 80, 120)
        self.assertEqual(result.status, PROGRESSING)
        self.assertEqual(result.stalled_rounds, 0)
        self.assertEqual(result.round_number, 1)

    def test_gap_narrowing_is_progress(self):
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0)

        # Round 1: gap = 40
        r1 = detector.check_deadlock(1, 80, 120)
        self.assertEqual(r1.status, PROGRESSING)

        # Round 2: gap = 30 (reduction 10 >= 2)
        r2 = detector.check_deadlock(2, 85, 115)
        self.assertEqual(r2.status, PROGRESSING)
        self.assertEqual(r2.stalled_rounds, 0)

        # Round 3: gap = 20 (reduction 10 >= 2)
        r3 = detector.check_deadlock(3, 90, 110)
        self.assertEqual(r3.status, PROGRESSING)

    def test_agreement_crossed_is_progressing(self):
        """When buyer_offer >= seller_offer, gap <= 0 means agreement possible."""
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 90, 110)
        # Round 3: offers cross (buyer offers 100, seller asks 95)
        result = detector.check_deadlock(3, 100, 95)
        self.assertEqual(result.status, PROGRESSING)
        self.assertEqual(result.stalled_rounds, 0)
        self.assertIn("crossed or met", result.explanation)

    def test_exact_meet_is_progressing(self):
        """When buyer_offer == seller_offer, gap = 0 means agreement."""
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 95, 105)
        result = detector.check_deadlock(3, 100, 100)
        self.assertEqual(result.status, PROGRESSING)
        self.assertEqual(result.stalled_rounds, 0)


class TestStalledNegotiation(unittest.TestCase):
    """Tests for stalled but not yet deadlocked negotiations."""

    def test_stalled_count_increments(self):
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0)

        detector.check_deadlock(1, 80, 120)   # gap = 40
        detector.check_deadlock(2, 82, 118)   # gap = 36 (reduction 4 >= 2) - progress
        # Now stall: no gap reduction
        r3 = detector.check_deadlock(3, 83, 117)  # gap = 34 (reduction 2 >= 2) - progress
        r4 = detector.check_deadlock(4, 83, 117)  # gap = 34 (reduction 0) - STALLED (1)
        self.assertEqual(r4.status, STALLED)
        self.assertEqual(r4.stalled_rounds, 1)

        r5 = detector.check_deadlock(5, 83, 117)  # gap = 34 (reduction 0) - STALLED (2)
        self.assertEqual(r5.status, STALLED)
        self.assertEqual(r5.stalled_rounds, 2)

    def test_stalled_resets_on_progress(self):
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 83, 117)   # progress
        detector.check_deadlock(3, 83, 117)   # stalled (1)
        detector.check_deadlock(4, 83, 117)   # stalled (2)
        # Now progress again
        r5 = detector.check_deadlock(5, 88, 112)  # gap = 24 (reduction 10) - progress
        self.assertEqual(r5.status, PROGRESSING)
        self.assertEqual(r5.stalled_rounds, 0)


class TestDeadlockDetection(unittest.TestCase):
    """Tests for deadlock detection and resolution suggestion."""

    def test_deadlock_detected_at_threshold(self):
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0)

        detector.check_deadlock(1, 80, 120)   # gap = 40
        detector.check_deadlock(2, 83, 117)   # gap = 34 (reduction 6) - progress
        detector.check_deadlock(3, 83, 117)   # stalled (1)
        detector.check_deadlock(4, 83, 117)   # stalled (2)
        result = detector.check_deadlock(5, 83, 117)  # stalled (3) -> DEADLOCK
        self.assertEqual(result.status, RESOLUTION_SUGGESTED)
        self.assertEqual(result.stalled_rounds, 3)
        self.assertIsNotNone(result.resolution_price)
        # Resolution should be midpoint: (83 + 117) / 2 = 100
        self.assertEqual(result.resolution_price, 100.0)

    def test_resolution_price_is_midpoint(self):
        detector = DeadlockDetector(stall_threshold=2, min_progress=1.0)

        detector.check_deadlock(1, 50, 150)   # gap = 100
        detector.check_deadlock(2, 50, 150)   # stalled (1)
        result = detector.check_deadlock(3, 50, 150)  # stalled (2) -> DEADLOCK
        self.assertEqual(result.resolution_price, 100.0)

    def test_resolution_price_with_different_offers(self):
        detector = DeadlockDetector(stall_threshold=2, min_progress=1.0)

        detector.check_deadlock(1, 90, 110)   # gap = 20
        detector.check_deadlock(2, 90, 110)   # stalled (1)
        result = detector.check_deadlock(3, 90, 110)  # stalled (2) -> DEADLOCK
        self.assertEqual(result.resolution_price, 100.0)


class TestBreakdown(unittest.TestCase):
    """Tests for breakdown at max rounds."""

    def test_breakdown_at_max_rounds(self):
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0, max_rounds=5)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 82, 118)
        detector.check_deadlock(3, 83, 117)
        detector.check_deadlock(4, 83, 117)
        result = detector.check_deadlock(5, 83, 117)  # max rounds = 5
        self.assertEqual(result.status, BREAKDOWN)
        self.assertIsNone(result.resolution_price)
        self.assertIn("broken down", result.explanation.lower())

    def test_breakdown_even_if_progressing(self):
        """Max rounds triggers breakdown even if there was progress."""
        detector = DeadlockDetector(stall_threshold=5, min_progress=1.0, max_rounds=3)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 90, 110)  # good progress
        result = detector.check_deadlock(3, 100, 105)  # max rounds reached
        self.assertEqual(result.status, BREAKDOWN)

    def test_agreement_at_max_rounds_prevents_breakdown(self):
        """Agreement (gap <= 0) at max_rounds should return PROGRESSING, not BREAKDOWN."""
        detector = DeadlockDetector(stall_threshold=3, min_progress=2.0, max_rounds=5)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 90, 110)
        detector.check_deadlock(3, 95, 105)
        detector.check_deadlock(4, 98, 102)
        # Round 5: offers cross (buyer 100, seller 95) - agreement reached at max_rounds
        result = detector.check_deadlock(5, 100, 95)
        self.assertEqual(result.status, PROGRESSING)
        self.assertEqual(result.stalled_rounds, 0)
        self.assertIn("crossed or met", result.explanation)
        self.assertNotEqual(result.status, BREAKDOWN)


class TestValidation(unittest.TestCase):
    """Input validation tests."""

    def test_negative_buyer_offer_raises(self):
        detector = DeadlockDetector()
        with self.assertRaises(ValueError):
            detector.check_deadlock(1, -10, 120)

    def test_negative_seller_offer_raises(self):
        detector = DeadlockDetector()
        with self.assertRaises(ValueError):
            detector.check_deadlock(1, 80, -10)

    def test_zero_offers_allowed(self):
        detector = DeadlockDetector()
        result = detector.check_deadlock(1, 0, 0)
        self.assertEqual(result.status, PROGRESSING)

    def test_non_numeric_offers_raise(self):
        detector = DeadlockDetector()
        with self.assertRaises(ValueError):
            detector.check_deadlock(1, "80", 120)
        with self.assertRaises(ValueError):
            detector.check_deadlock(1, 80, "120")

    def test_boolean_offers_raise(self):
        detector = DeadlockDetector()
        with self.assertRaises(ValueError):
            detector.check_deadlock(1, True, 120)

    def test_invalid_round_number_raises(self):
        detector = DeadlockDetector()
        with self.assertRaises(ValueError):
            detector.check_deadlock(0, 80, 120)
        with self.assertRaises(ValueError):
            detector.check_deadlock(-1, 80, 120)
        with self.assertRaises(ValueError):
            detector.check_deadlock(1.5, 80, 120)

    def test_boolean_round_raises(self):
        detector = DeadlockDetector()
        with self.assertRaises(ValueError):
            detector.check_deadlock(True, 80, 120)


class TestResetAndHistory(unittest.TestCase):
    """Tests for reset and history functionality."""

    def test_reset_clears_state(self):
        detector = DeadlockDetector(stall_threshold=2, min_progress=1.0)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 80, 120)  # stalled (1)
        detector.check_deadlock(3, 80, 120)  # deadlock
        detector.reset()

        # After reset, should be like new
        result = detector.check_deadlock(1, 90, 110)
        self.assertEqual(result.status, PROGRESSING)
        self.assertEqual(result.stalled_rounds, 0)
        self.assertEqual(result.round_number, 1)

    def test_get_history_returns_correct_data(self):
        detector = DeadlockDetector(stall_threshold=2, min_progress=1.0)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 82, 118)
        history = detector.get_history()

        self.assertEqual(history["buyer_offers"], [80, 82])
        self.assertEqual(history["seller_offers"], [120, 118])
        self.assertEqual(history["stalled_count"], 0)


class TestStatelessFunction(unittest.TestCase):
    """Tests for the stateless check_deadlock_simple function."""

    def test_simple_check_works(self):
        result = check_deadlock_simple(1, 80, 120, stall_threshold=3, min_progress=2.0)
        self.assertEqual(result.status, PROGRESSING)

    def test_simple_check_with_history(self):
        # First round
        r1 = check_deadlock_simple(1, 80, 120, stall_threshold=3, min_progress=2.0, history=None)
        history1 = {
            "buyer_offers": [80],
            "seller_offers": [120],
            "stalled_count": r1.stalled_rounds,
            "last_gap": 40.0,
        }

        # Second round with progress
        r2 = check_deadlock_simple(2, 85, 115, stall_threshold=3, min_progress=2.0, history=history1)
        self.assertEqual(r2.status, PROGRESSING)
        self.assertEqual(r2.stalled_rounds, 0)

    def test_simple_check_deadlock_with_history(self):
        # Build up to deadlock
        history = None
        for rnd in range(1, 4):
            result = check_deadlock_simple(
                rnd, 80, 120,
                stall_threshold=2, min_progress=1.0,
                history=history
            )
            # Update history
            history = {
                "buyer_offers": [80] * rnd,
                "seller_offers": [120] * rnd,
                "stalled_count": result.stalled_rounds,
                "last_gap": 40.0,
            }

        # Should detect deadlock by round 3
        self.assertEqual(result.status, RESOLUTION_SUGGESTED)

    def test_history_validation_raises_on_mismatched_lengths(self):
        """History with mismatched buyer/seller offer lengths should raise ValueError."""
        history = {
            "buyer_offers": [80, 85],
            "seller_offers": [120],
            "stalled_count": 0,
            "last_gap": 40.0,
        }
        with self.assertRaises(ValueError):
            check_deadlock_simple(3, 90, 110, history=history)

    def test_history_validation_raises_on_negative_stalled_count(self):
        """History with negative stalled_count should raise ValueError."""
        history = {
            "buyer_offers": [80],
            "seller_offers": [120],
            "stalled_count": -1,
            "last_gap": 40.0,
        }
        with self.assertRaises(ValueError):
            check_deadlock_simple(2, 85, 115, history=history)


class TestEdgeCases(unittest.TestCase):
    """Edge case tests."""

    def test_min_progress_zero(self):
        """With min_progress=0, any gap reduction counts as progress."""
        detector = DeadlockDetector(stall_threshold=3, min_progress=0.0)

        detector.check_deadlock(1, 80, 120)
        detector.check_deadlock(2, 80.1, 119.9)  # tiny reduction
        result = detector.check_deadlock(3, 80.2, 119.8)  # tiny reduction
        self.assertEqual(result.status, PROGRESSING)

    def test_large_gap_small_progress(self):
        """Large gap with small progress threshold."""
        detector = DeadlockDetector(stall_threshold=3, min_progress=0.5)

        detector.check_deadlock(1, 10, 1000)  # gap = 990
        detector.check_deadlock(2, 11, 999)   # gap = 988 (reduction 2)
        result = detector.check_deadlock(3, 11, 999)  # stalled
        self.assertEqual(result.status, STALLED)

    def test_detector_independent_instances(self):
        """Two detectors should not share state."""
        d1 = DeadlockDetector(stall_threshold=2, min_progress=1.0)
        d2 = DeadlockDetector(stall_threshold=2, min_progress=1.0)

        d1.check_deadlock(1, 80, 120)
        d1.check_deadlock(2, 80, 120)  # stalled for d1

        result = d2.check_deadlock(1, 80, 120)  # fresh for d2
        self.assertEqual(result.status, PROGRESSING)
        self.assertEqual(result.stalled_rounds, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)