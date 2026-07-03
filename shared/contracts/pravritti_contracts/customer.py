from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class Customer360(BaseModel):
    customer_id: str
    name: str
    age: int
    gender: str
    city: str
    occupation: str
    monthly_income: float
    tenure_months: int
    products_held: list[str] = Field(default_factory=list)
    avg_monthly_balance: float
    salary_credit_flag: bool
    salary_credit_regularity: float
    recent_salary_increase_pct: float
    bureau_score: Optional[int] = None
    active_loans: Optional[int] = None
    utilization_ratio: Optional[float] = None
    dpd_max_12m: Optional[int] = None
    app_logins_30d: Optional[int] = None
    loan_page_views_30d: Optional[int] = None
    campaign_clicks_90d: Optional[int] = None
    consent_status: Optional[str] = None


class FeatureFreshness(BaseModel):
    feature_name: str
    source: str
    feature_timestamp: Optional[datetime] = None
    is_available: bool = True
    gap_reason: Optional[str] = None


class FeatureVector(BaseModel):
    customer_id: str
    features: dict[str, float | int | str | bool | None] = Field(default_factory=dict)
    freshness: list[FeatureFreshness] = Field(default_factory=list)
    generated_at: datetime = Field(default_factory=datetime.utcnow)
