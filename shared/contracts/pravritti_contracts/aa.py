from datetime import datetime
from enum import Enum

from pydantic import BaseModel, Field


class ConsentStatus(str, Enum):
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    REVOKED = "REVOKED"
    EXPIRED = "EXPIRED"


class ConsentPurpose(BaseModel):
    code: str = "103"
    text: str = "Loan underwriting"


class ConsentArtefact(BaseModel):
    consent_handle: str
    consent_id: str | None = None
    customer_vua: str
    customer_id: str
    purpose: ConsentPurpose
    fi_types: list[str] = Field(default_factory=lambda: ["DEPOSIT"])
    data_range: dict[str, str] = Field(default_factory=dict)
    frequency: dict[str, int | str] = Field(default_factory=dict)
    expiry: datetime | None = None
    status: ConsentStatus = ConsentStatus.PENDING
    signed_artefact: str = "<ECDH-omitted-in-sandbox>"
    created_at: datetime = Field(default_factory=datetime.utcnow)


class FIRequest(BaseModel):
    session_id: str
    consent_id: str
    customer_id: str
    created_at: datetime = Field(default_factory=datetime.utcnow)


class FIData(BaseModel):
    session_id: str
    customer_id: str
    data: dict = Field(default_factory=dict)
