"""Mock Sahamati / ReBIT Account Aggregator gateway.

Implements the consent-artefact lifecycle (PENDING -> ACTIVE -> REVOKED/EXPIRED)
and the FI request/fetch flow faithfully enough to demo real AA mechanics.
Real ECDH/JWS crypto is omitted (`signed_artefact` is a placeholder string) —
production would add key-material exchange and encrypted FI payloads; this
sandbox exists purely to exercise the consent state machine end-to-end.
"""
import os
import uuid
from datetime import datetime, timedelta, timezone

import pandas as pd
from fastapi import FastAPI, HTTPException, Request
from pravritti_contracts.envelope import failure, success
from sqlalchemy import select

from .db import ConsentRow, FISessionRow, SessionLocal
from pravritti_contracts.cors import add_cors

DATA_PATH = os.environ.get("CUSTOMER_DATA_PATH", "/data/artifacts/customers.csv")

app = FastAPI(title="sandbox-aa")
add_cors(app)
_df: pd.DataFrame | None = None


def _load_df() -> pd.DataFrame:
    global _df
    if _df is None:
        _df = pd.read_csv(DATA_PATH)
    return _df


@app.get("/health")
def health():
    return {"status": "ok", "service": "sandbox-aa"}


def _artefact_dict(row: ConsentRow) -> dict:
    return {
        "consentHandle": row.consent_handle,
        "consentId": row.consent_id,
        "customerVua": row.customer_vua,
        "customerId": row.customer_id,
        "purpose": {"code": row.purpose_code, "text": row.purpose_text},
        "fiTypes": row.fi_types.split(","),
        "dataRange": {"from": row.data_range_from, "to": row.data_range_to},
        "frequency": {"unit": row.frequency_unit, "value": row.frequency_value},
        "expiry": row.expiry,
        "status": row.status,
        "keyMaterial": "<ECDH-omitted-in-sandbox>",
        "signedArtefact": row.signed_artefact,
        "createdAt": row.created_at,
    }


@app.post("/Consent")
async def create_consent(request: Request):
    body = await request.json()
    customer_id = body.get("customer_id") or body.get("customerId")
    customer_vua = body.get("customer_vua") or body.get("customerVua") or "9999@mock-aa"
    if not customer_id:
        return failure("ERR_BAD_REQUEST", "customer_id is required", 400)

    purpose = body.get("purpose", {"code": "103", "text": "Loan underwriting"})
    fi_types = body.get("fi_types", ["DEPOSIT"])
    data_range = body.get("data_range", {"from": "2025-01-01", "to": "2026-12-31"})
    frequency = body.get("frequency", {"unit": "MONTH", "value": 1})
    expiry = body.get("expiry") or (datetime.now(timezone.utc) + timedelta(days=365)).isoformat()

    handle = f"consent-handle-{uuid.uuid4().hex[:12]}"
    row = ConsentRow(
        consent_handle=handle, consent_id=None, customer_id=customer_id, customer_vua=customer_vua,
        purpose_code=purpose.get("code", "103"), purpose_text=purpose.get("text", "Loan underwriting"),
        fi_types=",".join(fi_types), data_range_from=data_range.get("from", ""), data_range_to=data_range.get("to", ""),
        frequency_unit=frequency.get("unit", "MONTH"), frequency_value=int(frequency.get("value", 1)),
        expiry=expiry, status="PENDING", created_at=datetime.now(timezone.utc).isoformat(),
    )
    with SessionLocal() as s:
        s.add(row)
        s.commit()
    return success({"consentHandle": handle, "status": "PENDING"})


@app.post("/Consent/{handle}/approve")
def approve_consent(handle: str):
    """Demo-convenience endpoint simulating the customer approving in the AA app."""
    with SessionLocal() as s:
        row = s.get(ConsentRow, handle)
        if not row:
            return failure("ERR_NOT_FOUND", "consent handle not found", 404)
        if row.status == "REVOKED":
            return failure("ERR_CONSENT_REVOKED", "consent already revoked", 409)
        row.status = "ACTIVE"
        row.consent_id = f"consent-{uuid.uuid4().hex[:12]}"
        row.signed_artefact = f"jws.sig.{uuid.uuid4().hex[:24]}"
        s.commit()
        return success(_artefact_dict(row))


def _find_by_id_or_handle(s, ident: str) -> ConsentRow | None:
    row = s.get(ConsentRow, ident)
    if row:
        return row
    stmt = select(ConsentRow).where(ConsentRow.consent_id == ident)
    return s.execute(stmt).scalar_one_or_none()


@app.get("/Consent/{consent_ident}")
def get_consent(consent_ident: str):
    with SessionLocal() as s:
        row = _find_by_id_or_handle(s, consent_ident)
        if not row:
            return failure("ERR_NOT_FOUND", "consent not found", 404)
        return success(_artefact_dict(row))


@app.post("/Consent/{consent_ident}/revoke")
def revoke_consent(consent_ident: str):
    with SessionLocal() as s:
        row = _find_by_id_or_handle(s, consent_ident)
        if not row:
            return failure("ERR_NOT_FOUND", "consent not found", 404)
        row.status = "REVOKED"
        s.commit()
        return success(_artefact_dict(row))


@app.post("/FI/request")
async def fi_request(request: Request):
    body = await request.json()
    customer_id = body.get("customer_id") or body.get("customerId")
    consent_ident = body.get("consent_id") or body.get("consentId") or body.get("consent_handle")
    with SessionLocal() as s:
        row = _find_by_id_or_handle(s, consent_ident) if consent_ident else None
        if not row:
            stmt = select(ConsentRow).where(ConsentRow.customer_id == customer_id).order_by(ConsentRow.created_at.desc())
            row = s.execute(stmt).scalars().first()
        if not row:
            return failure("ERR_NOT_FOUND", "no consent found for customer", 404)
        if row.status != "ACTIVE":
            return failure("ERR_CONSENT_INACTIVE", f"consent status is {row.status}, not ACTIVE", 403)

        session_id = f"fi-session-{uuid.uuid4().hex[:12]}"
        fi_row = FISessionRow(
            session_id=session_id, consent_id=row.consent_id, customer_id=row.customer_id,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        s.add(fi_row)
        s.commit()
        return success({"sessionId": session_id, "consentId": row.consent_id})


@app.get("/FI/fetch/{session_id}")
def fi_fetch(session_id: str):
    with SessionLocal() as s:
        fi_row = s.get(FISessionRow, session_id)
        if not fi_row:
            return failure("ERR_NOT_FOUND", "FI session not found", 404)
        consent_row = s.execute(
            select(ConsentRow).where(ConsentRow.consent_id == fi_row.consent_id)
        ).scalar_one_or_none()
        if not consent_row or consent_row.status != "ACTIVE":
            return failure("ERR_CONSENT_INACTIVE", "consent no longer ACTIVE", 403)

        df = _load_df()
        match = df[df["customer_id"] == fi_row.customer_id]
        if match.empty:
            return failure("ERR_NOT_FOUND", "customer not found in source data", 404)
        r = match.iloc[0]

        transactions = []
        credits, debits = float(r["monthly_credits_avg"]), float(r["monthly_debits_avg"])
        for m in range(6):
            transactions.append({
                "txnId": f"TXN{m}01", "type": "CREDIT", "mode": "UPI",
                "amount": round(credits, 2), "narration": "SALARY CREDIT",
            })
            transactions.append({
                "txnId": f"TXN{m}02", "type": "DEBIT", "mode": "UPI",
                "amount": round(debits, 2), "narration": "AGGREGATE SPEND",
            })

        fi_data = {
            "Account": {
                "Profile": {"Holders": {"Holder": [{"name": r["name"], "dob": "", "mobile": ""}]}},
                "Summary": {
                    "currentBalance": round(float(r["avg_monthly_balance"]), 2),
                    "type": "SAVINGS",
                    "branch": r["city"],
                },
                "Transactions": {"Transaction": transactions},
            }
        }
        return success({"sessionId": session_id, "customerId": fi_row.customer_id, "fiData": fi_data})
