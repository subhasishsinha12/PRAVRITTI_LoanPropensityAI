"""Feature registry + online feature serving.

Owns the AA consent relationship end-to-end (request/approve/revoke) since
AA-sourced bank-statement features are the ones that are consent-gated.
Never calls sandbox URLs directly outside of the adapter classes in
`adapters.py` — those are the swappable integration boundary.
"""
import os
import uuid
from datetime import datetime, timezone

import httpx
import yaml
from fastapi import FastAPI
from pravritti_contracts.envelope import failure, success
from pravritti_contracts.exceptions import ConsentInactiveError

from .adapters import AAAdapterImpl, BureauAdapterImpl, CBSAdapterImpl
from .db import ConsentLink, FeatureRow, SessionLocal
from pravritti_contracts.cors import add_cors

GOVERNANCE_URL = os.environ.get("GOVERNANCE_URL", "http://governance:8000")
FEATURES_YAML = os.path.join(os.path.dirname(__file__), "features.yaml")

app = FastAPI(title="feature-store")
add_cors(app)
cbs = CBSAdapterImpl()
aa = AAAdapterImpl()
bureau = BureauAdapterImpl()

with open(FEATURES_YAML) as f:
    _REGISTRY = yaml.safe_load(f)["features"]


@app.get("/health")
def health():
    return {"status": "ok", "service": "feature-store"}


@app.get("/registry")
def registry():
    return success({"features": _REGISTRY})


async def _log_data_access(customer_id: str, source: str, purpose: str, consent_id: str | None = None):
    record = {
        "access_id": str(uuid.uuid4()), "customer_id": customer_id, "source": source,
        "purpose": purpose, "consent_id": consent_id,
        "accessed_at": datetime.now(timezone.utc).isoformat(),
    }
    try:
        async with httpx.AsyncClient() as client:
            await client.post(f"{GOVERNANCE_URL}/data-access", json=record, timeout=3)
    except httpx.RequestError:
        pass


def _consent_link_dict(link: ConsentLink | None) -> dict:
    if not link:
        return {"status": "NONE", "consent_handle": None, "consent_id": None}
    return {
        "status": link.status, "consent_handle": link.consent_handle,
        "consent_id": link.consent_id, "customer_vua": link.customer_vua,
    }


@app.get("/consent/{customer_id}")
def get_consent(customer_id: str):
    with SessionLocal() as s:
        link = s.get(ConsentLink, customer_id)
        return success(_consent_link_dict(link))


@app.post("/consent/request/{customer_id}")
async def request_consent(customer_id: str, customer_vua: str | None = None):
    vua = customer_vua or f"{customer_id.lower()}@mock-aa"
    artefact = await aa.request_consent(customer_id, vua)
    with SessionLocal() as s:
        link = s.get(ConsentLink, customer_id) or ConsentLink(customer_id=customer_id)
        link.consent_handle = artefact["consentHandle"]
        link.consent_id = None
        link.customer_vua = vua
        link.status = "PENDING"
        link.updated_at = datetime.now(timezone.utc).isoformat()
        s.merge(link)
        s.commit()
    return success({"customer_id": customer_id, "consent_handle": artefact["consentHandle"], "status": "PENDING"})


@app.post("/consent/approve/{customer_id}")
async def approve_consent(customer_id: str):
    with SessionLocal() as s:
        link = s.get(ConsentLink, customer_id)
        if not link or not link.consent_handle:
            return failure("ERR_NOT_FOUND", "no pending consent for customer", 404)
        artefact = await aa.approve_consent(link.consent_handle)
        link.consent_id = artefact["consentId"]
        link.status = artefact["status"]
        link.updated_at = datetime.now(timezone.utc).isoformat()
        s.merge(link)
        s.commit()
        return success(_consent_link_dict(link))


@app.post("/consent/revoke/{customer_id}")
async def revoke_consent(customer_id: str):
    with SessionLocal() as s:
        link = s.get(ConsentLink, customer_id)
        if not link or not (link.consent_id or link.consent_handle):
            return failure("ERR_NOT_FOUND", "no consent for customer", 404)
        ident = link.consent_id or link.consent_handle
        artefact = await aa.revoke_consent(ident)
        link.status = artefact["status"]
        link.updated_at = datetime.now(timezone.utc).isoformat()
        s.merge(link)
        s.commit()
        return success(_consent_link_dict(link))


async def _materialize(customer_id: str) -> tuple[dict, list[dict]]:
    features: dict = {}
    freshness: list[dict] = []
    now = datetime.now(timezone.utc).isoformat()

    try:
        customer = await cbs.get_customer(customer_id)
        accounts = await cbs.get_accounts(customer_id)
        await _log_data_access(customer_id, "cbs", "loan underwriting - relationship profile")
        cbs_fields = {
            "age": customer["age"], "gender": customer["gender"], "city": customer["city"],
            "occupation": customer["occupation"], "monthly_income": customer["monthlyIncome"],
            "tenure_months": customer["tenureMonths"], "avg_monthly_balance": customer["avgMonthlyBalance"],
            "salary_credit_flag": customer["salaryCreditFlag"],
            "salary_credit_regularity": customer["salaryCreditRegularity"],
            "recent_salary_increase_pct": customer["recentSalaryIncreasePct"],
            "app_logins_30d": customer["appLogins30d"], "loan_page_views_30d": customer["loanPageViews30d"],
            "emi_calculator_uses_30d": customer["emiCalculatorUses30d"],
            "campaign_clicks_90d": customer["campaignClicks90d"], "branch_visits_90d": customer["branchVisits90d"],
            "products_held": ",".join(a["productType"] for a in accounts["accounts"]),
        }
        features.update(cbs_fields)
        for name in cbs_fields:
            source = "behaviour" if name in (
                "app_logins_30d", "loan_page_views_30d", "emi_calculator_uses_30d",
                "campaign_clicks_90d", "branch_visits_90d") else "cbs"
            freshness.append({"feature_name": name, "source": source, "feature_timestamp": now, "is_available": True})
    except Exception as e:
        freshness.append({"feature_name": "cbs_profile", "source": "cbs", "is_available": False, "gap_reason": str(e)})

    try:
        report = await bureau.get_credit_report(customer_id)
        await _log_data_access(customer_id, "bureau", "loan underwriting - credit report")
        bureau_fields = {
            "bureau_score": report["score"], "enquiries_6m": report["enquiries6m"],
            "active_loans": report["activeLoans"], "utilization_ratio": report["utilizationRatio"],
            "dpd_max_12m": report["dpdMax12m"], "vintage_months": report["vintageMonths"],
        }
        features.update(bureau_fields)
        for name in bureau_fields:
            freshness.append({"feature_name": name, "source": "bureau", "feature_timestamp": now, "is_available": True})
    except Exception as e:
        freshness.append({"feature_name": "bureau_report", "source": "bureau", "is_available": False, "gap_reason": str(e)})

    aa_feature_names = [
        "monthly_credits_avg", "monthly_debits_avg", "bounce_count_6m",
        "existing_emi_outflow", "discretionary_spend_ratio", "balance_volatility",
    ]
    with SessionLocal() as s:
        link = s.get(ConsentLink, customer_id)
    if link and link.status == "ACTIVE" and link.consent_id:
        try:
            fi_data = await aa.fetch_fi_data(customer_id, link.consent_id)
            await _log_data_access(customer_id, "aa", "loan underwriting - bank statement analysis", link.consent_id)
            txns = fi_data["Account"]["Transactions"]["Transaction"]
            credits = [t["amount"] for t in txns if t["type"] == "CREDIT"]
            debits = [t["amount"] for t in txns if t["type"] == "DEBIT"]
            avg_credit = sum(credits) / len(credits) if credits else 0.0
            avg_debit = sum(debits) / len(debits) if debits else 0.0
            aa_fields = {
                "monthly_credits_avg": avg_credit, "monthly_debits_avg": avg_debit,
                "bounce_count_6m": 0, "existing_emi_outflow": max(0.0, avg_debit - avg_credit * 0.5),
                "discretionary_spend_ratio": 0.2, "balance_volatility": 0.1,
            }
            features.update(aa_fields)
            for name in aa_feature_names:
                freshness.append({"feature_name": name, "source": "aa", "feature_timestamp": now, "is_available": True})
        except ConsentInactiveError as e:
            for name in aa_feature_names:
                freshness.append({"feature_name": name, "source": "aa", "is_available": False, "gap_reason": str(e)})
    else:
        for name in aa_feature_names:
            freshness.append({
                "feature_name": name, "source": "aa", "is_available": False,
                "gap_reason": "AA consent not ACTIVE — request consent to unlock bank-statement features",
            })

    if "existing_emi_outflow" in features and features.get("monthly_income"):
        features["foir"] = round(features["existing_emi_outflow"] / features["monthly_income"], 4)
        freshness.append({"feature_name": "foir", "source": "derived", "feature_timestamp": now, "is_available": True})
    else:
        freshness.append({"feature_name": "foir", "source": "derived", "is_available": False,
                           "gap_reason": "requires existing_emi_outflow from AA"})

    with SessionLocal() as s:
        row = s.get(FeatureRow, customer_id) or FeatureRow(customer_id=customer_id)
        row.features = features
        row.freshness = freshness
        row.generated_at = now
        s.merge(row)
        s.commit()

    return features, freshness


@app.post("/materialize/{customer_id}")
async def materialize(customer_id: str):
    features, freshness = await _materialize(customer_id)
    return success({"customer_id": customer_id, "features": features, "freshness": freshness})


@app.get("/features/{customer_id}")
async def get_features(customer_id: str):
    features, freshness = await _materialize(customer_id)
    return success({
        "customer_id": customer_id, "features": features, "freshness": freshness,
        "generated_at": datetime.now(timezone.utc).isoformat(),
    })
