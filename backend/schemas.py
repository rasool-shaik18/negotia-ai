from datetime import datetime, timezone
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field, ConfigDict


class NegotiationStatus(str, Enum):
    ONGOING = "ongoing"
    AGREEMENT = "agreement"
    BREAKDOWN = "breakdown"


class MoveAction(str, Enum):
    OFFER = "offer"
    COUNTEROFFER = "counteroffer"
    ACCEPT = "accept"
    REJECT = "reject"
    WALK_AWAY = "walk_away"


class Agent(BaseModel):
    model_config = ConfigDict(extra="ignore")
    agent_id: str
    name: str
    role: str
    goals: list[str] = Field(default_factory=list)
    personality: str = "Professional"
    constraints: dict[str, Any] = Field(default_factory=dict)


class Offer(BaseModel):
    amount: Optional[float] = None
    terms: dict[str, Any] = Field(default_factory=dict)
    description: str = ""


class NegotiationMove(BaseModel):
    sender_id: str
    action: MoveAction
    message: str
    offer: Optional[Offer] = None
    rationale: str = ""


class Message(BaseModel):
    sender_id: str
    content: str
    round_number: int
    offer: Optional[Offer] = None
    decision: Optional[str] = None
    rationale: str = ""
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class TokenUsage(BaseModel):
    """Token usage tracking for a negotiation session."""
    total_tokens: int = 0
    input_tokens: int = 0
    output_tokens: int = 0
    actual_total_tokens: int = 0
    actual_input_tokens: int = 0
    actual_output_tokens: int = 0
    estimated_total_tokens: int = 0
    estimated_input_tokens: int = 0
    estimated_output_tokens: int = 0
    turns: list[dict[str, Any]] = Field(default_factory=list)


class NegotiationSession(BaseModel):
    session_id: str
    scenario_name: str
    agents: list[Agent]
    current_agent_index: int = 0
    current_round: int = 1
    max_rounds: int = 5
    status: NegotiationStatus = NegotiationStatus.ONGOING
    history: list[Message] = Field(default_factory=list)
    concession_metrics: dict[str, list[float]] = Field(default_factory=dict)
    last_offer_by_agent: dict[str, float] = Field(default_factory=dict)
    outcome_reason: Optional[str] = None
    mediator_interventions: int = 0
    deadlock_detected: bool = False
    deadlock_round: Optional[int] = None
    deadlock_reason: Optional[str] = None
    deadlock_resolution: Optional[float] = None
    token_usage: TokenUsage = Field(default_factory=TokenUsage)
