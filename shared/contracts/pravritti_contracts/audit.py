from datetime import datetime

from pydantic import BaseModel, Field


class DecisionAuditRecord(BaseModel):
    audit_id: str
    customer_id: str
    cycle_id: str
    snapshot_hash: str
    model_versions: dict[str, str] = Field(default_factory=dict)
    scores: dict = Field(default_factory=dict)
    reasoning_trace: list[str] = Field(default_factory=list)
    decision: dict = Field(default_factory=dict)
    actor: str = "agent"
    override: dict | None = None
    created_at: datetime = Field(default_factory=datetime.utcnow)


class DataAccessRecord(BaseModel):
    access_id: str
    customer_id: str
    source: str  # cbs | aa | bureau | ekyc | derived
    purpose: str
    consent_id: str | None = None
    accessed_at: datetime = Field(default_factory=datetime.utcnow)
