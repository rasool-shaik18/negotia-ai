"""Token Usage Tracker module for the Multi-Agent Negotiation Simulator.

Provides token consumption tracking across negotiation runs, including
per-turn breakdowns and separate input/output token counts.

Usage:
    from backend.token_tracker import TokenTracker
    tracker = TokenTracker()
    tracker.track_turn(turn_number=1, call_type="agent_move", input_tokens=150, output_tokens=80)
    total = tracker.get_total()
    per_turn = tracker.get_per_turn()
    tracker.reset()
"""

from .tracker import TokenTracker, TurnTokenUsage

__all__ = ["TokenTracker", "TurnTokenUsage"]