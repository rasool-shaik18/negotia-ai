"""
Counteroffer Evaluation and Concession Module
==============================================

Part of the Multi-Negotiation Simulator (Infosys Springboard Internship Project).

This module evaluates an incoming negotiation offer and decides whether the
agent should ACCEPT, COUNTER, or REJECT it. When the decision is COUNTER, it
also generates a reasonable counteroffer and manages the agent's concessions
across negotiation rounds.

The module is pure Python (standard library only) and is written to be simple
and beginner-friendly so it can be plugged into the main simulator later.
"""

from dataclasses import dataclass
from typing import Optional, Union

# Accepted decision values
ACCEPT = "ACCEPT"
COUNTER = "COUNTER"
REJECT = "REJECT"

# Accepted negotiation roles
BUYER = "buyer"
SELLER = "seller"

Number = Union[int, float]


@dataclass
class EvaluationResult:
    """Structured result returned by evaluate_offer()."""

    decision: str                 # "ACCEPT", "COUNTER" or "REJECT"
    counteroffer: Optional[float] # The agent's counter price (only for COUNTER)
    concession_amount: float      # How far the agent moved this round
    explanation: str              # Plain-English reason for the decision
    round_number: int             # The negotiation round this result is for


def _validate_inputs(
    role: str,
    target_price: Number,
    limit_price: Number,
    incoming_offer: Number,
    current_round: int,
    max_rounds: int,
) -> str:
    """Check every input and return the normalised role.

    Raises a clear ValueError for anything invalid so the caller knows exactly
    what went wrong (negative prices, wrong types, bad rounds, etc.).
    """

    # --- Role ---
    if not isinstance(role, str):
        raise ValueError("role must be a string, e.g. 'buyer' or 'seller'.")
    normalised_role = role.strip().lower()
    if normalised_role not in (BUYER, SELLER):
        raise ValueError("role must be either 'buyer' or 'seller'.")

    # --- Prices (must be real numbers, not bools, and not negative) ---
    for name, value in (
        ("target_price", target_price),
        ("limit_price", limit_price),
        ("incoming_offer", incoming_offer),
    ):
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError(f"{name} must be a number (int or float).")
        if value < 0:
            raise ValueError(f"{name} cannot be negative.")

    # --- Target / limit ordering depends on the role ---
    if normalised_role == BUYER:
        # Buyer wants a LOW price: target is the low goal, limit is the max.
        if target_price > limit_price:
            raise ValueError(
                "For a buyer, target_price must be <= limit_price "
                "(target is the ideal low price, limit is the highest you'll pay)."
            )
    else:  # SELLER
        # Seller wants a HIGH price: target is the high goal, limit is the min.
        if target_price < limit_price:
            raise ValueError(
                "For a seller, target_price must be >= limit_price "
                "(target is the ideal high price, limit is the lowest you'll accept)."
            )

    # --- Rounds (must be whole, positive numbers) ---
    for name, value in (("current_round", current_round), ("max_rounds", max_rounds)):
        if isinstance(value, bool) or not isinstance(value, int):
            raise ValueError(f"{name} must be a whole number (int).")
        if value < 1:
            raise ValueError(f"{name} must be at least 1.")

    if current_round > max_rounds:
        raise ValueError("current_round cannot be greater than max_rounds.")

    return normalised_role


def _concession_price(
    role: str,
    target_price: Number,
    limit_price: Number,
    current_round: int,
    max_rounds: int,
) -> float:
    """Work out the agent's price for a given round.

    The agent starts at its target and gradually moves toward its limit as the
    rounds go by. The same formula works for both roles:

        price = target + (limit - target) * (round / max_rounds)

    * Buyer  -> target < limit, so the price rises toward the limit.
    * Seller -> target > limit, so the price falls toward the limit.
    """

    fraction = min(current_round / max_rounds, 1.0)  # never go past the limit
    return round(target_price + (limit_price - target_price) * fraction, 2)


def evaluate_offer(
    role: str,
    target_price: Number,
    limit_price: Number,
    incoming_offer: Number,
    current_round: int,
    max_rounds: int = 10,
) -> EvaluationResult:
    """Evaluate an incoming offer and decide ACCEPT / COUNTER / REJECT.

    Parameters
    ----------
    role : "buyer" or "seller"
        Which side the agent is on.
    target_price : number
        The agent's ideal price (low for a buyer, high for a seller).
    limit_price : number
        The agent's walk-away price (highest a buyer pays, lowest a seller takes).
    incoming_offer : number
        The price the other party is offering right now.
    current_round : int
        The current negotiation round (starts at 1).
    max_rounds : int, optional
        Total rounds planned for the negotiation (default 10). Used only to
        pace the concessions.

    Returns
    -------
    EvaluationResult
        decision, counteroffer, concession_amount, explanation, round_number.
    """

    # 1) Validate everything first.
    role = _validate_inputs(
        role, target_price, limit_price, incoming_offer, current_round, max_rounds
    )

    # 2) Work out the agent's price for this round and the concession made.
    this_round_price = _concession_price(
        role, target_price, limit_price, current_round, max_rounds
    )
    previous_price = (
        _concession_price(role, target_price, limit_price, current_round - 1, max_rounds)
        if current_round > 1
        else float(target_price)
    )
    concession_amount = round(abs(this_round_price - previous_price), 2)

    # 3) Decide ACCEPT / COUNTER / REJECT based on the role and limits.
    if role == BUYER:
        if incoming_offer <= target_price:
            decision = ACCEPT
        elif incoming_offer >= limit_price:
            decision = REJECT
        else:
            decision = COUNTER
    else:  # SELLER
        if incoming_offer >= target_price:
            decision = ACCEPT
        elif incoming_offer <= limit_price:
            decision = REJECT
        else:
            decision = COUNTER

    # 4) Build the result.
    # The counteroffer must never be worse for our agent than the incoming offer:
    #   * Buyer  -> never counter HIGHER than the offer (but still within budget).
    #   * Seller -> never counter LOWER  than the offer (but still above minimum).
    # this_round_price is already inside [target, limit], so clamping with the
    # incoming offer keeps us within limits and avoids overshooting.
    if decision == COUNTER:
        if role == BUYER:
            counteroffer = min(this_round_price, incoming_offer)
        else:  # SELLER
            counteroffer = max(this_round_price, incoming_offer)
    else:
        counteroffer = None

    explanation = _build_explanation(
        role, decision, target_price, limit_price, incoming_offer,
        counteroffer, concession_amount, current_round,
    )

    return EvaluationResult(
        decision=decision,
        counteroffer=counteroffer,
        concession_amount=concession_amount,
        explanation=explanation,
        round_number=current_round,
    )


def _build_explanation(
    role, decision, target_price, limit_price, incoming_offer,
    counteroffer, concession_amount, current_round,
) -> str:
    """Create a short, plain-English reason for the decision."""

    side = "Buyer" if role == BUYER else "Seller"

    if decision == ACCEPT:
        return (
            f"{side} accepts: the incoming offer {incoming_offer} is at or better "
            f"than the {side.lower()}'s target of {target_price}."
        )
    if decision == REJECT:
        return (
            f"{side} rejects: the incoming offer {incoming_offer} has reached or "
            f"crossed the {side.lower()}'s limit of {limit_price}."
        )
    return (
        f"{side} counters at {counteroffer} in round {current_round}: the offer "
        f"{incoming_offer} is between target ({target_price}) and limit "
        f"({limit_price}), so the agent concedes {concession_amount} toward its limit."
    )


# ---------------------------------------------------------------------------
# Test examples (run this file directly to see them)
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    print("=== BUYER EXAMPLE ===")
    print("Goal: buy low. Target = 80, Limit (max) = 120.\n")

    buyer_cases = [
        (100, 1),  # between target and limit -> COUNTER
        (80, 2),   # at target -> ACCEPT
        (120, 3),  # at limit -> REJECT
    ]
    for offer, rnd in buyer_cases:
        result = evaluate_offer("buyer", 80, 120, offer, rnd, max_rounds=10)
        print(f"Round {rnd}, incoming offer {offer}:")
        print(f"  decision          : {result.decision}")
        print(f"  counteroffer      : {result.counteroffer}")
        print(f"  concession_amount : {result.concession_amount}")
        print(f"  explanation       : {result.explanation}\n")

    print("=== SELLER EXAMPLE ===")
    print("Goal: sell high. Target = 200, Limit (min) = 150.\n")

    seller_cases = [
        (180, 1),  # between limit and target -> COUNTER
        (200, 2),  # at target -> ACCEPT
        (150, 3),  # at limit -> REJECT
    ]
    for offer, rnd in seller_cases:
        result = evaluate_offer("seller", 200, 150, offer, rnd, max_rounds=10)
        print(f"Round {rnd}, incoming offer {offer}:")
        print(f"  decision          : {result.decision}")
        print(f"  counteroffer      : {result.counteroffer}")
        print(f"  concession_amount : {result.concession_amount}")
        print(f"  explanation       : {result.explanation}\n")

    print("=== INVALID INPUT EXAMPLE ===")
    try:
        evaluate_offer("buyer", 80, 120, -5, 1)
    except ValueError as error:
        print(f"  Caught expected error: {error}")

    # --- Regression tests for Bug 1: counteroffer never worse than the offer ---
    print("\n=== BUG 1 FIX VERIFICATION ===")

    def check(label, condition):
        print(f"  [{'PASS' if condition else 'FAIL'}] {label}")
        return condition

    all_ok = True

    # Buyer: counteroffer must be <= incoming offer, and within budget (<= limit).
    buyer_fix = evaluate_offer("buyer", 80, 120, 85, 10, max_rounds=10)
    all_ok &= check(
        f"Buyer round 10, offer 85 -> counter {buyer_fix.counteroffer} (<= 85)",
        buyer_fix.decision == COUNTER
        and buyer_fix.counteroffer is not None
        and buyer_fix.counteroffer <= 85
        and buyer_fix.counteroffer <= 120,
    )

    # Seller: counteroffer must be >= incoming offer, and above minimum (>= limit).
    seller_fix = evaluate_offer("seller", 200, 150, 180, 10, max_rounds=10)
    all_ok &= check(
        f"Seller round 10, offer 180 -> counter {seller_fix.counteroffer} (>= 180)",
        seller_fix.decision == COUNTER
        and seller_fix.counteroffer is not None
        and seller_fix.counteroffer >= 180
        and seller_fix.counteroffer >= 150,
    )

    print(f"\n  Overall: {'ALL TESTS PASSED' if all_ok else 'SOME TESTS FAILED'}")