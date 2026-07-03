from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class ActionType(str, Enum):
    SEND_OUTREACH = "SEND_OUTREACH"
    NOTIFY_RM = "NOTIFY_RM"
    REQUEST_AA_CONSENT = "REQUEST_AA_CONSENT"
    ROUTE_TO_REVIEW = "ROUTE_TO_REVIEW"
    INITIATE_LOS = "INITIATE_LOS"
    NO_ACTION = "NO_ACTION"


class Offer(BaseModel):
    product: str
    amount: float
    rate_band: str
    tenor_months: int


class RunnerUp(BaseModel):
    action_type: ActionType
    product: str | None = None
    expected_value: float
    reason: str


class NBADecision(BaseModel):
    decision_id: str
    customer_id: str
    action_type: ActionType
    product: str | None = None
    channel: str | None = None
    offer: Offer | None = None
    send_time: datetime | None = None
    message_id: str | None = None
    message_text: str | None = None
    confidence: float = 0.0
    expected_value: float = 0.0
    reason_codes: list[str] = Field(default_factory=list)
    runners_up: list[RunnerUp] = Field(default_factory=list)
    created_at: datetime = Field(default_factory=datetime.utcnow)


class OutreachEvent(BaseModel):
    event_id: str
    customer_id: str
    channel: str
    message_id: str
    message_text: str
    product: str | None = None
    sent_at: datetime = Field(default_factory=datetime.utcnow)
    status: str = "SENT"
    response: str | None = None
    responded_at: datetime | None = None


class Override(BaseModel):
    override_id: str
    decision_id: str
    actor: str
    action: str  # approve | modify | reject
    comment: str
    created_at: datetime = Field(default_factory=datetime.utcnow)
