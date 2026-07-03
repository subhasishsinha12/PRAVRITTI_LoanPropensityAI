"""Human labels + improvement advice for model features, so reason codes read
as prose a relationship manager or judge can act on, not raw column names."""

HUMAN_LABELS = {
    "age": "Age",
    "gender": "Gender",
    "city": "City",
    "occupation": "Occupation",
    "monthly_income": "Monthly income",
    "tenure_months": "Relationship tenure",
    "avg_monthly_balance": "Average monthly balance",
    "salary_credit_flag": "Salary credit detected",
    "salary_credit_regularity": "Salary credit regularity",
    "recent_salary_increase_pct": "Recent salary increase",
    "bureau_score": "Bureau score",
    "enquiries_6m": "Credit enquiries (6m)",
    "active_loans": "Active loans",
    "utilization_ratio": "Credit utilisation",
    "dpd_max_12m": "Worst delinquency (12m)",
    "vintage_months": "Bureau file vintage",
    "app_logins_30d": "App logins (30d)",
    "loan_page_views_30d": "Loan-page views (30d)",
    "emi_calculator_uses_30d": "EMI-calculator uses (30d)",
    "campaign_clicks_90d": "Campaign clicks (90d)",
    "branch_visits_90d": "Branch visits (90d)",
    "monthly_credits_avg": "Average monthly credits",
    "monthly_debits_avg": "Average monthly debits",
    "bounce_count_6m": "Bounced payments (6m)",
    "existing_emi_outflow": "Existing EMI outflow",
    "discretionary_spend_ratio": "Discretionary spend ratio",
    "balance_volatility": "Balance volatility",
}

IMPROVEMENT_ADVICE = {
    "utilization_ratio": "Pay down revolving balances to bring utilisation under 30%.",
    "dpd_max_12m": "Clear overdue dues promptly and avoid missed EMIs going forward.",
    "bounce_count_6m": "Maintain sufficient buffer balance to avoid mandate bounces.",
    "existing_emi_outflow": "Consolidate or close smaller loans to free up repayment headroom.",
    "enquiries_6m": "Space out new credit applications to reduce enquiry-driven risk signal.",
    "balance_volatility": "Keep account balances more stable across the month.",
    "salary_credit_regularity": "Route salary credits to this account consistently every month.",
    "discretionary_spend_ratio": "Reduce discretionary spend relative to income to improve affordability.",
    "active_loans": "Close or consolidate existing loans before applying for a new one.",
    "recent_salary_increase_pct": "A documented salary hike would strengthen eligibility.",
    "vintage_months": "A longer banking relationship builds a stronger credit file over time.",
    "app_logins_30d": "Engage more with digital banking channels to build an active profile.",
}


def human_label(feature: str) -> str:
    return HUMAN_LABELS.get(feature, feature.replace("_", " ").capitalize())


def advice_for(feature: str) -> str | None:
    return IMPROVEMENT_ADVICE.get(feature)
