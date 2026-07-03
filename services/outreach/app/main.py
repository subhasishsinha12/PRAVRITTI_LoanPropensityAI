"""Channel simulator: stores every outreach event, lets the demo fake a
customer response, and — for RM channel — posts a talking-points brief to
sandbox-cbs's RM notification intake.
"""
import os
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, Request
from pravritti_contracts.envelope import failure, success
from sqlalchemy import select

from .db import OutreachEventRow, SessionLocal
from pravritti_contracts.cors import add_cors

CBS_BASE_URL = os.environ.get("CBS_BASE_URL", "http://sandbox-cbs:8000")
CBS_CLIENT_ID = os.environ.get("CBS_CLIENT_ID", "pravritti-demo-client")
CBS_CLIENT_SECRET = os.environ.get("CBS_CLIENT_SECRET", "pravritti-demo-secret")
AGENT_CORE_URL = os.environ.get("AGENT_CORE_URL", "http://agent-core:8000")

app = FastAPI(title="outreach")
add_cors(app)


@app.get("/health")
def health():
    return {"status": "ok", "service": "outreach"}


async def _notify_rm(customer_id: str, talking_points: list[str]):
    try:
        async with httpx.AsyncClient() as client:
            tok = await client.post(
                f"{CBS_BASE_URL}/oauth2/token",
                data={"grant_type": "client_credentials", "client_id": CBS_CLIENT_ID, "client_secret": CBS_CLIENT_SECRET},
                timeout=5,
            )
            token = tok.json()["data"]["access_token"]
            await client.post(
                f"{CBS_BASE_URL}/api/v1/notifications/rm",
                json={"customerId": customer_id, "talkingPoints": talking_points},
                headers={"Authorization": f"Bearer {token}"}, timeout=5,
            )
    except Exception:
        pass


def _event_dict(r: OutreachEventRow) -> dict:
    return {
        "event_id": r.event_id, "customer_id": r.customer_id, "channel": r.channel,
        "message_id": r.message_id, "message_text": r.message_text, "product": r.product,
        "sent_at": r.sent_at, "status": r.status, "response": r.response, "responded_at": r.responded_at,
    }


@app.post("/send")
async def send(request: Request):
    body = await request.json()
    event_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    channel = body["channel"]
    with SessionLocal() as s:
        row = OutreachEventRow(
            event_id=event_id, customer_id=body["customer_id"], channel=channel,
            message_id=body.get("message_id", ""), message_text=body.get("message_text", ""),
            product=body.get("product"), sent_at=now, status="SENT",
        )
        s.add(row)
        s.commit()

    if channel in ("RM_CALL", "NOTIFY_RM"):
        talking_points = body.get("talking_points") or [body.get("message_text", "")]
        await _notify_rm(body["customer_id"], talking_points)

    return success({"event_id": event_id, "status": "SENT"})


@app.get("/feed")
def feed(customer_id: str | None = None, limit: int = 100):
    with SessionLocal() as s:
        stmt = select(OutreachEventRow).order_by(OutreachEventRow.sent_at.desc()).limit(limit)
        if customer_id:
            stmt = stmt.where(OutreachEventRow.customer_id == customer_id)
        rows = s.execute(stmt).scalars().all()
        return success({"events": [_event_dict(r) for r in rows]})


@app.get("/last-sent/{customer_id}")
def last_sent(customer_id: str):
    with SessionLocal() as s:
        stmt = select(OutreachEventRow).where(OutreachEventRow.customer_id == customer_id).order_by(
            OutreachEventRow.sent_at.desc()
        )
        row = s.execute(stmt).scalars().first()
        if not row:
            return success(None)
        return success(_event_dict(row))


@app.post("/simulate-response/{event_id}")
async def simulate_response(event_id: str, request: Request):
    body = await request.json() if request.headers.get("content-length", "0") != "0" else {}
    response = body.get("response", "CLICKED")
    with SessionLocal() as s:
        row = s.get(OutreachEventRow, event_id)
        if not row:
            return failure("ERR_NOT_FOUND", "outreach event not found", 404)
        row.status = "RESPONDED"
        row.response = response
        row.responded_at = datetime.now(timezone.utc).isoformat()
        s.merge(row)
        s.commit()
        result = _event_dict(row)

    try:
        async with httpx.AsyncClient() as client:
            await client.post(
                f"{AGENT_CORE_URL}/agent/feedback",
                json={"customer_id": result["customer_id"], "event_id": event_id,
                      "channel": result["channel"], "outcome": response},
                timeout=5,
            )
    except httpx.RequestError:
        pass

    return success(result)
