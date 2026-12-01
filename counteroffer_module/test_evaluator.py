"""
Automated tests for the Counteroffer Evaluation & Concession Module.

Run this file directly to see a clear pass/fail summary:

    py counteroffer_module/test_evaluator.py

Uses only the Python standard library (unittest) - no extra installs needed.
"""

import os
import sys
import unittest

# Make sure the test file can import evaluator.py from the same folder,
# no matter which directory the tests are launched from.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from evaluator import (  # noqa: E402  (import after sys.path setup)
    ACCEPT,
    COUNTER,
    REJECT,
    EvaluationResult,
    evaluate_offer,
)


class TestBuyer(unittest.TestCase):
    """Buyer: wants a LOW price. Target = 80, Limit (max) = 120."""

    TARGET = 80
    LIMIT = 120

    def test_buyer_accepts_at_or_below_target(self):
        for offer in (70, 80):
            result = evaluate_offer("buyer", self.TARGET, self.LIMIT, offer, 1)
            self.assertIsInstance(result, EvaluationResult)
            self.assertEqual(result.decision, ACCEPT)
            self.assertIsNone(result.counteroffer)

    def test_buyer_rejects_at_or_above_limit(self):
        for offer in (120, 150):
            result = evaluate_offer("buyer", self.TARGET, self.LIMIT, offer, 1)
            self.assertEqual(result.decision, REJECT)
            self.assertIsNone(result.counteroffer)

    def test_buyer_counters_between_target_and_limit(self):
        result = evaluate_offer("buyer", self.TARGET, self.LIMIT, 100, 1)
        self.assertEqual(result.decision, COUNTER)
        self.assertIsNotNone(result.counteroffer)


class TestSeller(unittest.TestCase):
    """Seller: wants a HIGH price. Target = 200, Limit (min) = 150."""

    TARGET = 200
    LIMIT = 150

    def test_seller_accepts_at_or_above_target(self):
        for offer in (200, 220):
            result = evaluate_offer("seller", self.TARGET, self.LIMIT, offer, 1)
            self.assertEqual(result.decision, ACCEPT)
            self.assertIsNone(result.counteroffer)

    def test_seller_rejects_at_or_below_limit(self):
        for offer in (150, 140):
            result = evaluate_offer("seller", self.TARGET, self.LIMIT, offer, 1)
            self.assertEqual(result.decision, REJECT)
            self.assertIsNone(result.counteroffer)

    def test_seller_counters_between_limit_and_target(self):
        result = evaluate_offer("seller", self.TARGET, self.LIMIT, 180, 1)
        self.assertEqual(result.decision, COUNTER)
        self.assertIsNotNone(result.counteroffer)


class TestCounterofferGeneration(unittest.TestCase):
    """The counteroffer must be valid and never worse than the incoming offer."""

    def test_buyer_counteroffer_not_worse_than_offer(self):
        # Round 10 would push the raw price to the limit (120); the clamp must
        # keep the counteroffer at or below the incoming offer (85).
        result = evaluate_offer("buyer", 80, 120, 85, 10, max_rounds=10)
        self.assertEqual(result.decision, COUNTER)
        self.assertLessEqual(result.counteroffer, 85)
        self.assertLessEqual(result.counteroffer, 120)  # within budget
        self.assertGreaterEqual(result.counteroffer, 80)  # not below target

    def test_seller_counteroffer_not_worse_than_offer(self):
        result = evaluate_offer("seller", 200, 150, 180, 10, max_rounds=10)
        self.assertEqual(result.decision, COUNTER)
        self.assertGreaterEqual(result.counteroffer, 180)
        self.assertGreaterEqual(result.counteroffer, 150)  # above minimum
        self.assertLessEqual(result.counteroffer, 200)      # not above target

    def test_counteroffer_is_none_when_not_countering(self):
        accept = evaluate_offer("buyer", 80, 120, 80, 1)
        reject = evaluate_offer("buyer", 80, 120, 120, 1)
        self.assertIsNone(accept.counteroffer)
        self.assertIsNone(reject.counteroffer)


class TestConcession(unittest.TestCase):
    """Concession = per-round movement toward the limit (constant step)."""

    def test_buyer_concession_amount_per_round(self):
        # (limit - target) / max_rounds = (120 - 80) / 10 = 4.0
        for rnd in (1, 5, 10):
            result = evaluate_offer("buyer", 80, 120, 100, rnd, max_rounds=10)
            self.assertAlmostEqual(result.concession_amount, 4.0, places=2)

    def test_seller_concession_amount_per_round(self):
        # (target - limit) / max_rounds = (200 - 150) / 10 = 5.0
        for rnd in (1, 5, 10):
            result = evaluate_offer("seller", 200, 150, 180, rnd, max_rounds=10)
            self.assertAlmostEqual(result.concession_amount, 5.0, places=2)

    def test_concession_limit_enforcement_buyer(self):
        # Across all rounds the counteroffer must stay within [target, limit].
        for rnd in range(1, 11):
            result = evaluate_offer("buyer", 80, 120, 100, rnd, max_rounds=10)
            self.assertGreaterEqual(result.counteroffer, 80)
            self.assertLessEqual(result.counteroffer, 120)

    def test_concession_limit_enforcement_seller(self):
        for rnd in range(1, 11):
            result = evaluate_offer("seller", 200, 150, 180, rnd, max_rounds=10)
            self.assertGreaterEqual(result.counteroffer, 150)
            self.assertLessEqual(result.counteroffer, 200)


class TestMultipleRounds(unittest.TestCase):
    """Concessions move gradually and monotonically toward the limit."""

    def test_buyer_moves_up_over_rounds(self):
        prices = [
            evaluate_offer("buyer", 80, 120, 100, rnd, max_rounds=10).counteroffer
            for rnd in range(1, 11)
        ]
        self.assertEqual(prices, sorted(prices))          # non-decreasing
        self.assertAlmostEqual(prices[0], 84.0, places=2)  # round 1
        self.assertAlmostEqual(prices[-1], 100.0, places=2)  # round 10 (clamped to offer 100)

    def test_seller_moves_down_over_rounds(self):
        prices = [
            evaluate_offer("seller", 200, 150, 180, rnd, max_rounds=10).counteroffer
            for rnd in range(1, 11)
        ]
        self.assertEqual(prices, sorted(prices, reverse=True))  # non-increasing
        self.assertAlmostEqual(prices[0], 195.0, places=2)  # round 1
        self.assertAlmostEqual(prices[-1], 180.0, places=2)  # round 10 (clamped to offer 180)


class TestValidation(unittest.TestCase):
    """Invalid inputs raise clear ValueError; zero is a valid offer."""

    def test_negative_offer_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("buyer", 80, 120, -5, 1)

    def test_zero_offer_is_allowed(self):
        # Zero is non-negative, so it must NOT raise; buyer happily accepts it.
        result = evaluate_offer("buyer", 80, 120, 0, 1)
        self.assertEqual(result.decision, ACCEPT)

    def test_invalid_role_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("manager", 80, 120, 100, 1)

    def test_non_numeric_price_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("buyer", 80, 120, "100", 1)

    def test_negative_target_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("buyer", -80, 120, 100, 1)

    def test_buyer_target_above_limit_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("buyer", 130, 120, 100, 1)

    def test_seller_target_below_limit_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("seller", 140, 150, 180, 1)

    def test_round_below_one_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("buyer", 80, 120, 100, 0)

    def test_round_above_max_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("buyer", 80, 120, 100, 11, max_rounds=10)

    def test_non_integer_round_raises(self):
        with self.assertRaises(ValueError):
            evaluate_offer("buyer", 80, 120, 100, 1.5)


if __name__ == "__main__":
    unittest.main(verbosity=2)