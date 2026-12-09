"""Token Usage Tracker for the Multi-Agent Negotiation Simulator.

Tracks token consumption across a complete negotiation run, including
per-turn breakdowns and separate input/output token counts.

Usage:
    tracker = TokenTracker()
    tracker.track_turn(turn_number=1, call_type="agent_move", input_tokens=150, output_tokens=80)
    total = tracker.get_total()
    per_turn = tracker.get_per_turn()
    tracker.reset()  # for new negotiation
"""

from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TurnTokenUsage:
    """Token usage for a single LLM call within a negotiation turn."""

    turn_number: int
    call_type: str  # "agent_move" or "mediator_hint"
    input_tokens: int
    output_tokens: int
    total_tokens: int
    is_estimated: bool = False  # True if estimated (no actual metadata)


class TokenTracker:
    """Tracks token usage across a complete negotiation run.

    Maintains:
    - Per-turn breakdown of input/output tokens
    - Running totals (input, output, total)
    - Separation of actual vs estimated token counts
    - Global totals across all LLM calls
    """

    def __init__(self):
        self._turns: List[TurnTokenUsage] = []
        self._total_input: int = 0
        self._total_output: int = 0
        self._total_estimated_input: int = 0
        self._total_estimated_output: int = 0

    def track_turn(
        self,
        turn_number: int,
        call_type: str,
        input_tokens: int,
        output_tokens: int,
        is_estimated: bool = False,
    ) -> None:
        """Record token usage for a single LLM call.

        Parameters
        ----------
        turn_number : int
            The negotiation turn number (1-based).
        call_type : str
            Type of LLM call ("agent_move" or "mediator_hint").
        input_tokens : int
            Number of input (prompt) tokens consumed.
        output_tokens : int
            Number of output (completion) tokens generated.
        is_estimated : bool
            True if token counts are estimated (not from actual API metadata).
        """
        if input_tokens < 0:
            raise ValueError("input_tokens cannot be negative.")
        if output_tokens < 0:
            raise ValueError("output_tokens cannot be negative.")

        turn = TurnTokenUsage(
            turn_number=turn_number,
            call_type=call_type,
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            total_tokens=input_tokens + output_tokens,
            is_estimated=is_estimated,
        )
        self._turns.append(turn)

        if is_estimated:
            self._total_estimated_input += input_tokens
            self._total_estimated_output += output_tokens
        else:
            self._total_input += input_tokens
            self._total_output += output_tokens

    def get_total(self) -> dict:
        """Return total token usage across all turns.

        Returns
        -------
        dict
            Keys: total_tokens, input_tokens, output_tokens,
                  estimated_input_tokens, estimated_output_tokens,
                  estimated_total_tokens, actual_total_tokens
        """
        actual_total = self._total_input + self._total_output
        estimated_total = self._total_estimated_input + self._total_estimated_output
        return {
            "total_tokens": actual_total + estimated_total,
            "input_tokens": self._total_input + self._total_estimated_input,
            "output_tokens": self._total_output + self._total_estimated_output,
            "actual_input_tokens": self._total_input,
            "actual_output_tokens": self._total_output,
            "actual_total_tokens": actual_total,
            "estimated_input_tokens": self._total_estimated_input,
            "estimated_output_tokens": self._total_estimated_output,
            "estimated_total_tokens": estimated_total,
        }

    def get_per_turn(self) -> List[dict]:
        """Return per-turn token usage breakdown.

        Returns
        -------
        list of dict
            Each dict has: turn_number, call_type, input_tokens, output_tokens,
            total_tokens, is_estimated
        """
        return [
            {
                "turn": t.turn_number,
                "call_type": t.call_type,
                "input_tokens": t.input_tokens,
                "output_tokens": t.output_tokens,
                "total_tokens": t.total_tokens,
                "is_estimated": t.is_estimated,
            }
            for t in self._turns
        ]

    def to_dict(self) -> dict:
        """Return complete token usage data for serialization.

        Returns
        -------
        dict
            Contains total summary + per-turn breakdown.
        """
        return {
            **self.get_total(),
            "turns": self.get_per_turn(),
        }

    def reset(self) -> None:
        """Reset all tracking data for a new negotiation."""
        self._turns.clear()
        self._total_input = 0
        self._total_output = 0
        self._total_estimated_input = 0
        self._total_estimated_output = 0

    def get_turn_count(self) -> int:
        """Return the number of tracked turns."""
        return len(self._turns)

    def get_actual_turns(self) -> List[dict]:
        """Return only turns with actual token usage (not estimated)."""
        return [t for t in self.get_per_turn() if not t["is_estimated"]]

    def get_estimated_turns(self) -> List[dict]:
        """Return only turns with estimated token usage."""
        return [t for t in self.get_per_turn() if t["is_estimated"]]
