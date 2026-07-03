"""Deterministic, explainable next-best-action policy engine (no RL).

EV = propensity x approval_probability x est_margin(product, amount), subject
to policy guards (min bureau, FOIR ceiling, fraud override, outreach
cool-off). Channel comes from the model's best_channel prediction; send_time
from a simple segment/hour-of-day rule. Returns the top action plus two
runners-up with their EV so callers can show "why this and not that."
"""
import uuid
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI, Request
from pravritti_contracts.envelope import success

from .templates import CONSENT_REQUEST_TEMPLATE, REVIEW_TEMPLATE, offer_message, rm_brief, soft_message
from pravritti_contracts.cors import add_cors

app = FastAPI(title="nba-engine")
add_cors(app)

# Documented assumptions: monthly rate + tenor + margin rate per product.
PRODUCT_PARAMS = {
    "PL": {"monthly_rate": 0.0110, "tenor": 48, "margin_rate": 0.08},
    "HL": {"monthly_rate": 0.0075, "tenor": 180, "margin_rate": 0.03},
    "LAP": {"monthly_rate": 0.0083, "tenor": 120, "margin_rate": 0.05},
    "BL": {"monthly_rate": 0.0104, "tenor": 60, "margin_rate": 0.06},
}
MIN_BUREAU_FOR_PREAPPROVED = 700
MAX_FOIR = 0.55
FRAUD_REVIEW_THRESHOLD = 0.30
COOL_OFF_DAYS = 14


@app.get("/health")
def health():
    return {"status": "ok", "service": "nba-engine"}


def _principal_from_emi(emi: float, monthly_rate: float, tenor: int) -> float:
    if emi <= 0:
        return 0.0
    return emi * (1 - (1 + monthly_rate) ** -tenor) / monthly_rate


def _rank_products(scores: dict) -> list[dict]:
    affordability_emi = scores.get("affordability_emi", 0.0)
    approval_probability = scores.get("approval_probability", 0.0)
    ranked = []
    for product, params in PRODUCT_PARAMS.items():
        propensity = scores.get(f"propensity_{product.lower()}", 0.0)
        amount = round(_principal_from_emi(affordability_emi, params["monthly_rate"], params["tenor"]), -3)
        margin = amount * params["margin_rate"]
        ev = propensity * approval_probability * margin
        ranked.append({
            "product": product, "propensity": propensity, "amount": amount,
            "tenor": params["tenor"], "expected_value": round(ev, 2),
        })
    ranked.sort(key=lambda r: r["expected_value"], reverse=True)
    return ranked


import re

_HOOK_PHRASES = {
    "salary_credit_regularity": "your salary credits are consistently regular",
    "loan_page_views_30d": "you've been actively exploring loan options",
    "emi_calculator_uses_30d": "you've been checking EMI affordability",
    "campaign_clicks_90d": "you've engaged with our recent offers",
    "bureau_score": "you maintain a strong credit history",
    "tenure_months": "you've been a long-standing customer",
    "monthly_income": "your income profile is strong",
    "utilization_ratio": "you manage your credit responsibly",
    "avg_monthly_balance": "you maintain healthy account balances",
}


def _reason_hook(reason_codes: list[dict]) -> str:
    positives = [c for c in reason_codes if c.get("direction") == "positive"]
    if not positives:
        return "based on your overall profile"
    feature = positives[0]["feature"]
    if feature in _HOOK_PHRASES:
        return f"since {_HOOK_PHRASES[feature]}"
    label = re.sub(r"\s*\(\d+[a-zA-Z]+\)", "", positives[0]["human_label"]).lower()
    return f"since your {label} looks strong"


@app.post("/decide")
async def decide(request: Request):
    body = await request.json()
    customer_id = body["customer_id"]
    name = body.get("name", customer_id)
    scores = body.get("scores", {})
    reason_codes_by_model = scores.get("reason_codes", {})
    foir = body.get("foir")
    bureau_score = body.get("bureau_score", 0)
    fraud_score = scores.get("fraud_score", 0.0)
    days_since_last_outreach = body.get("days_since_last_outreach")
    aa_gaps: list[str] = body.get("aa_gaps", [])

    decision_id = str(uuid.uuid4())
    ranked = _rank_products(scores)
    best = ranked[0]
    runners_up = [
        {"action_type": "SEND_OUTREACH", "product": r["product"], "expected_value": r["expected_value"],
         "reason": f"{r['product']} EV ranked #{i+2}"}
        for i, r in enumerate(ranked[1:3])
    ]
    reason_codes = reason_codes_by_model.get(f"propensity_{best['product'].lower()}", [])
    reason_hook = _reason_hook(reason_codes)
    best_channel = scores.get("best_channel", "WHATSAPP")

    def base_decision(**overrides) -> dict:
        d = {
            "decision_id": decision_id, "customer_id": customer_id, "action_type": "NO_ACTION",
            "product": None, "channel": None, "offer": None, "send_time": None, "message_id": None,
            "message_text": None, "confidence": 0.0, "expected_value": 0.0,
            "reason_codes": [c["human_label"] for c in reason_codes],
            "runners_up": runners_up, "created_at": datetime.now(timezone.utc).isoformat(),
        }
        d.update(overrides)
        return d

    if fraud_score > FRAUD_REVIEW_THRESHOLD:
        return success(base_decision(
            action_type="ROUTE_TO_REVIEW", confidence=fraud_score,
            message_text=REVIEW_TEMPLATE.format(name=name, reason=f"elevated fraud score ({fraud_score:.2f})"),
        ))

    if aa_gaps and best["propensity"] > 0.30:
        return success(base_decision(
            action_type="REQUEST_AA_CONSENT", product=best["product"], confidence=best["propensity"],
            message_text=CONSENT_REQUEST_TEMPLATE.format(name=name),
        ))

    if days_since_last_outreach is not None and days_since_last_outreach < COOL_OFF_DAYS:
        return success(base_decision(
            action_type="NO_ACTION",
            message_text=f"Cool-off active ({days_since_last_outreach}d since last outreach, needs {COOL_OFF_DAYS}d)",
        ))

    if foir is not None and foir > MAX_FOIR:
        return success(base_decision(
            action_type="ROUTE_TO_REVIEW", confidence=0.5,
            message_text=REVIEW_TEMPLATE.format(name=name, reason=f"FOIR {foir:.0%} exceeds {MAX_FOIR:.0%} policy ceiling"),
        ))

    pre_approved = bureau_score >= MIN_BUREAU_FOR_PREAPPROVED
    send_hour = {"RM_CALL": 11, "WHATSAPP": 19, "PUSH": 20, "SMS": 12, "EMAIL": 9}.get(best_channel, 19)
    send_time = (datetime.now(timezone.utc) + timedelta(days=1)).replace(
        hour=send_hour, minute=30, second=0, microsecond=0
    ).isoformat()

    if pre_approved:
        offer = {"product": best["product"], "amount": best["amount"], "rate_band": "standard", "tenor_months": best["tenor"]}
        message_text = offer_message(best["product"], name, best["amount"], best["tenor"], reason_hook)
    else:
        offer = None
        message_text = soft_message(best["product"], name, reason_hook)

    if best_channel == "RM_CALL":
        return success(base_decision(
            action_type="NOTIFY_RM", product=best["product"], channel=best_channel, offer=offer,
            send_time=send_time, message_id=f"tmpl-{best['product'].lower()}-rm",
            message_text=rm_brief(best["product"], name, best["amount"], reason_hook),
            confidence=best["propensity"], expected_value=best["expected_value"],
        ))

    return success(base_decision(
        action_type="SEND_OUTREACH", product=best["product"], channel=best_channel, offer=offer,
        send_time=send_time, message_id=f"tmpl-{best['product'].lower()}-{'offer' if pre_approved else 'soft'}",
        message_text=message_text, confidence=best["propensity"], expected_value=best["expected_value"],
    ))
