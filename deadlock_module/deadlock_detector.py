"""
Deadlock Detection Module
=========================

Part of the Multi-Negotiation Simulator (Infosys Springboard Internship Project).

This module monitors a negotiation and detects when it has stalled (deadlock)
after a configurable number of consecutive rounds without meaningful progress.

When a deadlock is detected, the module can suggest a resolution attempt
(e.g., a compromise price) or declare a breakdown if resolution is unlikely.

The module is pure Python (standard library only) and follows the same
beginner-friendly style as the counteroffer module.
"""

from dataclasses import dataclass
from typing import List, Optional, Union

# Status values returned by the detector
PROGRESSING = "PROGRESSING"
STALLED = "STALLED"
DEADLOCK_DETECTED = "DEADLOCK_DETECTED"
RESOLUTION_SUGGESTED = "RESOLUTION_SUGGESTED"
BREAKDOWN = "BREAKDOWN"

# Negotiation roles (same as counteroffer module)
BUYER = "buyer"
SELLER = "seller"

Number = Union[int, float]


@dataclass
class DeadlockResult:
    """Structured result returned by check_deadlock()."""

    status: str                    # PROGRESSING, STALLED, DEADLOCK_DETECTED, RESOLUTION_SUGGESTED, BREAKDOWN
    stalled_rounds: int            # How many consecutive rounds have been stalled
    threshold: int                 # The configured N threshold
    resolution_price: Optional[float]  # Suggested compromise price (if any)
    explanation: str               # Plain-English reason for the status
    round_number: int              # The current negotiation round


class DeadlockDetector:
    """
    Monitors a negotiation for deadlock (stalling) over consecutive rounds.

    A negotiation is considered "stalled" when the gap between the buyer's
    highest offer and the seller's lowest offer has not narrowed by at least
    a minimum progress amount for N consecutive rounds.

    Usage:
        detector = DeadlockDetector(stall_threshold=3, min_progress=1.0)
        result = detector.check_deadlock(round_number, buyer_offer, seller_offer)
    """

    def __init__(
        self,
        stall_threshold: int = 3,
        min_progress: float = 1.0,
        max_rounds: int = 20,
    ):
        """
        Initialize the deadlock detector.

        Parameters
        ----------
        stall_threshold : int
            Number of consecutive stalled rounds (N) before declaring deadlock.
            Default is 3 rounds.
        min_progress : float
            Minimum gap reduction per round to count as "progress".
            Default is 1.0 (price units).
        max_rounds : int
            Maximum total rounds allowed. If reached without agreement,
            triggers breakdown. Default is 20.
        """
        if not isinstance(stall_threshold, int) or stall_threshold < 1:
            raise ValueError("stall_threshold must be a positive integer (>= 1).")
        if not isinstance(min_progress, (int, float)) or min_progress < 0:
            raise ValueError("min_progress must be a non-negative number.")
        if not isinstance(max_rounds, int) or max_rounds < 1:
            raise ValueError("max_rounds must be a positive integer (>= 1).")

        self.stall_threshold = stall_threshold
        self.min_progress = float(min_progress)
        self.max_rounds = max_rounds

        # Internal state
        self._buyer_offers: List[float] = []
        self._seller_offers: List[float] = []
        self._stalled_count = 0
        self._last_gap: Optional[float] = None

    def check_deadlock(
        self,
        round_number: int,
        buyer_offer: Number,
        seller_offer: Number,
    ) -> DeadlockResult:
        """
        Check if the negotiation is stalled or in deadlock.

        Parameters
        ----------
        round_number : int
            Current round (starts at 1).
        buyer_offer : number
            The buyer's current offer (what they're willing to pay).
        seller_offer : number
            The seller's current offer (what they're willing to accept).

        Returns
        -------
        DeadlockResult
            Status, stalled round count, threshold, resolution suggestion,
            explanation, and round number.
        """
        # Validate inputs
        self._validate_inputs(round_number, buyer_offer, seller_offer)

        # Record offers
        self._buyer_offers.append(float(buyer_offer))
        self._seller_offers.append(float(seller_offer))

        # Calculate current gap (seller_offer - buyer_offer)
        # Positive gap means they haven't met yet
        current_gap = seller_offer - buyer_offer

        # If offers have crossed (agreement reached), not a deadlock
        # This check comes FIRST - agreement takes precedence over max rounds
        if current_gap <= 0:
            self._stalled_count = 0
            self._last_gap = current_gap
            return DeadlockResult(
                status=PROGRESSING,
                stalled_rounds=0,
                threshold=self.stall_threshold,
                resolution_price=None,
                explanation=(
                    f"Offers have crossed or met (gap = {current_gap:.2f}). "
                    f"Agreement is possible."
                ),
                round_number=round_number,
            )

        # Check if max rounds reached (only if no agreement yet)
        if round_number >= self.max_rounds:
            return DeadlockResult(
                status=BREAKDOWN,
                stalled_rounds=self._stalled_count,
                threshold=self.stall_threshold,
                resolution_price=None,
                explanation=(
                    f"Maximum rounds ({self.max_rounds}) reached without agreement. "
                    f"Negotiation has broken down."
                ),
                round_number=round_number,
            )

        # First round: just record the gap, no stall yet
        if self._last_gap is None:
            self._last_gap = current_gap
            self._stalled_count = 0
            return DeadlockResult(
                status=PROGRESSING,
                stalled_rounds=0,
                threshold=self.stall_threshold,
                resolution_price=None,
                explanation=(
                    f"Round {round_number}: initial gap is {current_gap:.2f}. "
                    f"Waiting for progress."
                ),
                round_number=round_number,
            )

        # Check if gap has narrowed by at least min_progress
        gap_reduction = self._last_gap - current_gap

        if gap_reduction >= self.min_progress:
            # Meaningful progress made
            # Save previous gap for explanation BEFORE updating
            previous_gap = self._last_gap
            self._stalled_count = 0
            self._last_gap = current_gap
            return DeadlockResult(
                status=PROGRESSING,
                stalled_rounds=0,
                threshold=self.stall_threshold,
                resolution_price=None,
                explanation=(
                    f"Gap narrowed by {gap_reduction:.2f} (from {previous_gap:.2f} "
                    f"to {current_gap:.2f}). Progress detected."
                ),
                round_number=round_number,
            )
        else:
            # No meaningful progress
            self._stalled_count += 1
            self._last_gap = current_gap

            # Check if we've hit the deadlock threshold
            if self._stalled_count >= self.stall_threshold:
                # Suggest a resolution: midpoint between current offers
                resolution_price = round((buyer_offer + seller_offer) / 2, 2)
                return DeadlockResult(
                    status=RESOLUTION_SUGGESTED,
                    stalled_rounds=self._stalled_count,
                    threshold=self.stall_threshold,
                    resolution_price=resolution_price,
                    explanation=(
                        f"Deadlock detected after {self._stalled_count} stalled rounds "
                        f"(threshold = {self.stall_threshold}). Gap is {current_gap:.2f} "
                        f"and has not narrowed by at least {self.min_progress:.2f} per round. "
                        f"Suggested compromise: {resolution_price:.2f}."
                    ),
                    round_number=round_number,
                )
            else:
                # Still stalled but not yet at threshold
                return DeadlockResult(
                    status=STALLED,
                    stalled_rounds=self._stalled_count,
                    threshold=self.stall_threshold,
                    resolution_price=None,
                    explanation=(
                        f"Stalled for {self._stalled_count} round(s) "
                        f"(threshold = {self.stall_threshold}). Gap is {current_gap:.2f}. "
                        f"Progress needed: {self.min_progress:.2f} per round."
                    ),
                    round_number=round_number,
                )

    def _validate_inputs(
        self,
        round_number: int,
        buyer_offer: Number,
        seller_offer: Number,
    ) -> None:
        """Validate all inputs."""
        if isinstance(round_number, bool) or not isinstance(round_number, int):
            raise ValueError("round_number must be a whole number (int).")
        if round_number < 1:
            raise ValueError("round_number must be at least 1.")

        for name, value in (("buyer_offer", buyer_offer), ("seller_offer", seller_offer)):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} must be a number (int or float).")
            if value < 0:
                raise ValueError(f"{name} cannot be negative.")

    def reset(self) -> None:
        """Reset the detector state for a new negotiation."""
        self._buyer_offers.clear()
        self._seller_offers.clear()
        self._stalled_count = 0
        self._last_gap = None

    def get_history(self) -> dict:
        """Return the offer history for analysis."""
        return {
            "buyer_offers": self._buyer_offers.copy(),
            "seller_offers": self._seller_offers.copy(),
            "stalled_count": self._stalled_count,
            "last_gap": self._last_gap,
        }


# ---------------------------------------------------------------------------
# Convenience function for simple one-off checks (stateless)
# ---------------------------------------------------------------------------

def check_deadlock_simple(
    round_number: int,
    buyer_offer: Number,
    seller_offer: Number,
    stall_threshold: int = 3,
    min_progress: float = 1.0,
    max_rounds: int = 20,
    history: Optional[dict] = None,
) -> DeadlockResult:
    """
    Stateless deadlock check for simple use cases.

    Creates a temporary detector, feeds it the history (if provided),
    and returns the result. Use this when you don't want to maintain
    a detector instance across rounds.

    Parameters
    ----------
    history : dict, optional
        Previous state from a previous call, containing:
        - buyer_offers: list of past buyer offers
        - seller_offers: list of past seller offers
        - stalled_count: int
        - last_gap: float

    Returns
    -------
    DeadlockResult
    """
    detector = DeadlockDetector(
        stall_threshold=stall_threshold,
        min_progress=min_progress,
        max_rounds=max_rounds,
    )

    # Replay history if provided
    if history:
        detector._buyer_offers = history.get("buyer_offers", []).copy()
        detector._seller_offers = history.get("seller_offers", []).copy()
        detector._stalled_count = history.get("stalled_count", 0)
        detector._last_gap = history.get("last_gap")

        # Validate history data
        if detector._buyer_offers and detector._seller_offers:
            if len(detector._buyer_offers) != len(detector._seller_offers):
                raise ValueError("buyer_offers and seller_offers must have the same length in history.")
        if detector._stalled_count < 0:
            raise ValueError("stalled_count in history cannot be negative.")

    return detector.check_deadlock(round_number, buyer_offer, seller_offer)


# ---------------------------------------------------------------------------
# Demo output (run this file directly for a clean project demo)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=== DEADLOCK DETECTION DEMO ===\n")

    # Example 1: Normal progress - no deadlock
    print("--- Example 1: Normal Progress ---")
    detector = DeadlockDetector(stall_threshold=3, min_progress=2.0)

    # Simulate a negotiation where gap keeps narrowing
    rounds = [
        (1, 80, 120),   # gap = 40
        (2, 85, 115),   # gap = 30 (reduction 10) - progress
        (3, 90, 110),   # gap = 20 (reduction 10) - progress
        (4, 95, 105),   # gap = 10 (reduction 10) - progress
        (5, 100, 102),  # gap = 2  (reduction 8)  - progress
    ]
    for rnd, buyer, seller in rounds:
        result = detector.check_deadlock(rnd, buyer, seller)
        print(f"Round {rnd}: {result.status} | {result.explanation}")

    print()

    # Example 2: Stalled negotiation leading to deadlock
    print("--- Example 2: Deadlock Detected ---")
    detector2 = DeadlockDetector(stall_threshold=3, min_progress=2.0)

    rounds2 = [
        (1, 80, 120),   # gap = 40
        (2, 82, 118),   # gap = 36 (reduction 4) - progress
        (3, 83, 117),   # gap = 34 (reduction 2) - progress (just at threshold)
        (4, 83, 117),   # gap = 34 (reduction 0) - STALLED (1)
        (5, 84, 116),   # gap = 32 (reduction 2) - progress? but min_progress=2, so exactly at threshold
        (6, 84, 116),   # gap = 32 (reduction 0) - STALLED (1)
        (7, 84, 116),   # gap = 32 (reduction 0) - STALLED (2)
        (8, 84, 116),   # gap = 32 (reduction 0) - STALLED (3) -> DEADLOCK
    ]
    for rnd, buyer, seller in rounds2:
        result = detector2.check_deadlock(rnd, buyer, seller)
        print(f"Round {rnd}: {result.status} | stalled={result.stalled_rounds} | {result.explanation}")
        if result.status == RESOLUTION_SUGGESTED:
            print(f"  >>> Resolution suggested: {result.resolution_price}")

    print()

    # Example 3: Breakdown at max rounds
    print("--- Example 3: Breakdown at Max Rounds ---")
    detector3 = DeadlockDetector(stall_threshold=3, min_progress=2.0, max_rounds=5)

    rounds3 = [
        (1, 80, 120),
        (2, 82, 118),
        (3, 83, 117),
        (4, 83, 117),
        (5, 83, 117),   # max rounds reached
    ]
    for rnd, buyer, seller in rounds3:
        result = detector3.check_deadlock(rnd, buyer, seller)
        print(f"Round {rnd}: {result.status} | {result.explanation}")

    print()

    # Example 4: Agreement reached (gap <= 0)
    print("--- Example 4: Agreement Reached ---")
    detector4 = DeadlockDetector(stall_threshold=3, min_progress=2.0)

    rounds4 = [
        (1, 80, 120),
        (2, 90, 110),
        (3, 100, 100),   # gap = 0 - agreement!
    ]
    for rnd, buyer, seller in rounds4:
        result = detector4.check_deadlock(rnd, buyer, seller)
        print(f"Round {rnd}: {result.status} | {result.explanation}")

    print()

    # Example 5: Using stateless function with history
    print("--- Example 5: Stateless Function with History ---")
    history = None
    buyer_offers = [80, 82, 83, 83]
    seller_offers = [120, 118, 117, 117]
    for i, (buyer, seller) in enumerate(zip(buyer_offers, seller_offers)):
        rnd = i + 1
        result = check_deadlock_simple(rnd, buyer, seller, stall_threshold=3, min_progress=2.0, history=history)
        print(f"Round {rnd}: {result.status} | {result.explanation}")
        # Update history for next call
        history = {
            "buyer_offers": buyer_offers[:rnd],
            "seller_offers": seller_offers[:rnd],
            "stalled_count": result.stalled_rounds,
            "last_gap": seller_offers[rnd-1] - buyer_offers[rnd-1],
        }