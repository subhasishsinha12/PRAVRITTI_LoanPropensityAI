"""Mock LOS decision flow: staged state machine EKYC -> RULES -> PRICING ->
DOCS -> APPROVED -> DISBURSED. Each stage is a POST that advances state with
a realistic payload; GET returns the full journey timeline for the dashboard.
"""
import uuid
from datetime import datetime, timezone

from fastapi import FastAPI, Request
from pravritti_contracts.envelope import failure, success
from sqlalchemy import select

from .adapters import BureauAdapterImpl, EKYCAdapterImpl
from .db import ApplicationRow, SessionLocal
from pravritti_contracts.cors import add_cors

app = FastAPI(title="los-gateway")
add_cors(app)
ekyc = EKYCAdapterImpl()
bureau = BureauAdapterImpl()

STAGE_ORDER = ["EKYC", "RULES", "PRICING", "DOCS", "APPROVED", "DISBURSED"]
RATE_BY_PRODUCT = {"PL": 0.125, "HL": 0.088, "LAP": 0.10, "BL": 0.135}


@app.get("/health")
def health():
    return {"status": "ok", "service": "los-gateway"}


def _app_dict(r: ApplicationRow) -> dict:
    return {
        "application_id": r.application_id, "customer_id": r.customer_id, "product": r.product,
        "requested_amount": r.requested_amount, "tenor_months": r.tenor_months, "stage": r.stage,
        "status": r.status, "pricing": r.pricing, "timeline": r.timeline,
        "created_at": r.created_at, "updated_at": r.updated_at,
    }


def _log(row: ApplicationRow, stage: str, note: str, payload: dict | None = None):
    entry = {"stage": stage, "at": datetime.now(timezone.utc).isoformat(), "note": note, "payload": payload or {}}
    row.timeline = row.timeline + [entry]
    row.updated_at = entry["at"]


@app.post("/application")
async def create_application(request: Request):
    body = await request.json()
    application_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    with SessionLocal() as s:
        row = ApplicationRow(
            application_id=application_id, customer_id=body["customer_id"], product=body["product"],
            requested_amount=float(body["requested_amount"]), tenor_months=int(body["tenor_months"]),
            stage="EKYC", status="IN_PROGRESS", timeline=[], created_at=now, updated_at=now,
        )
        _log(row, "CREATED", "Application initiated")
        s.add(row)
        s.commit()
        return success(_app_dict(row))


@app.post("/application/{application_id}/advance")
async def advance(application_id: str):
    with SessionLocal() as s:
        row = s.get(ApplicationRow, application_id)
        if not row:
            return failure("ERR_NOT_FOUND", "application not found", 404)
        if row.status != "IN_PROGRESS":
            return success(_app_dict(row))

        if row.stage == "EKYC":
            result = await ekyc.verify(row.customer_id)
            if result.get("status") == "SUCCESS":
                row.stage = "RULES"
                _log(row, "EKYC", "Identity verified", result["data"])
            else:
                row.status = "REJECTED"
                _log(row, "EKYC", "eKYC verification failed", result)

        elif row.stage == "RULES":
            result = await bureau.get_credit_report(row.customer_id)
            if result.get("status") == "SUCCESS" and result["data"]["score"] >= 650:
                row.stage = "PRICING"
                _log(row, "RULES", "Bureau rules passed", {"score": result["data"]["score"]})
            else:
                row.status = "REJECTED"
                _log(row, "RULES", "Bureau rules failed", result.get("data", {}))

        elif row.stage == "PRICING":
            rate = RATE_BY_PRODUCT.get(row.product, 0.12)
            monthly_rate = rate / 12
            n = row.tenor_months
            emi = row.requested_amount * monthly_rate * (1 + monthly_rate) ** n / ((1 + monthly_rate) ** n - 1)
            row.pricing = {"annual_rate": rate, "emi": round(emi, 2), "amount": row.requested_amount, "tenor_months": n}
            row.stage = "DOCS"
            _log(row, "PRICING", "Pricing computed", row.pricing)

        elif row.stage == "DOCS":
            row.stage = "APPROVED"
            _log(row, "DOCS", "Documents collected and verified")

        elif row.stage == "APPROVED":
            row.stage = "DISBURSED"
            row.status = "DISBURSED"
            _log(row, "DISBURSED", "Funds disbursed to customer account")

        s.merge(row)
        s.commit()
        return success(_app_dict(row))


@app.get("/application/{application_id}")
def get_application(application_id: str):
    with SessionLocal() as s:
        row = s.get(ApplicationRow, application_id)
        if not row:
            return failure("ERR_NOT_FOUND", "application not found", 404)
        return success(_app_dict(row))


@app.get("/applications")
def list_applications(customer_id: str | None = None):
    with SessionLocal() as s:
        stmt = select(ApplicationRow).order_by(ApplicationRow.created_at.desc())
        if customer_id:
            stmt = stmt.where(ApplicationRow.customer_id == customer_id)
        rows = s.execute(stmt).scalars().all()
        return success({"applications": [_app_dict(r) for r in rows]})
