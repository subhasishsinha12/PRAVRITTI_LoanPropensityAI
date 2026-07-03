from datetime import datetime

from pydantic import BaseModel, Field


class ReasonCode(BaseModel):
    feature: str
    human_label: str
    direction: str  # "positive" | "negative"
    impact_pct: float  # signed, normalized |SHAP| share


class ImprovementHint(BaseModel):
    feature: str
    human_label: str
    advice: str


class ScoreBundle(BaseModel):
    customer_id: str
    scored_at: datetime = Field(default_factory=datetime.utcnow)
    model_versions: dict[str, str] = Field(default_factory=dict)

    propensity_pl: float
    propensity_hl: float
    propensity_lap: float
    propensity_bl: float

    approval_probability: float
    fraud_score: float
    affordability_emi: float
    clv_36m: float
    best_channel: str

    reason_codes: dict[str, list[ReasonCode]] = Field(default_factory=dict)
    what_can_improve: dict[str, list[ImprovementHint]] = Field(default_factory=dict)
