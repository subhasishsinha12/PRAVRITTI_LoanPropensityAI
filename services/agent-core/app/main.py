"""Observe -> Reason -> Decide -> Act -> Learn agent loop, run per customer
per cycle as an explicit, inspectable state machine.
"""
import hashlib
import json
import os
import uuid
from datetime import datetime, timezone

import httpx
from fastapi import FastAPI, Request
from pravritti_contracts.envelope import failure, success
from sqlalchemy import select

from .adapters import CBSAdapterImpl
from .db import CycleRow, LearningStatRow, SessionLocal
from .reasoning import get_reasoner
from pravritti_contracts.cors import add_cors

FEATURE_STORE_URL = os.environ.get("FEATURE_STORE_URL", "http://feature-store:8000")
MODEL_SERVICE_URL = os.environ.get("MODEL_SERVICE_URL", "http://model-service:8000")
NBA_ENGINE_URL = os.environ.get("NBA_ENGINE_URL", "http://nba-engine:8000")
OUTREACH_URL = os.environ.get("OUTREACH_URL", "http://outreach:8000")
GOVERNANCE_URL = os.environ.get("GOVERNANCE_URL", "http://governance:8000")

HITL_OFFER_THRESHOLD = 1_000_000
HITL_FRAUD_BAND = (0.15, 0.30)

app = FastAPI(title="agent-core")
add_cors(app)
cbs = CBSAdapterImpl()
reasoner = get_reasoner()


@app.get("/health")
def health():
    return {"status": "ok", "service": "agent-core", "reasoning_provider": type(reasoner).__name__}


async def _get(client: httpx.AsyncClient, url: str, **kwargs) -> dict:
    resp = await client.get(url, timeout=15, **kwargs)
    body = resp.json()
    if body.get("status") != "SUCCESS":
        raise ValueError(f"{url} -> {body.get('message', body)}")
    return body["data"]


async def _post(client: httpx.AsyncClient, url: str, json_body: dict | None = None, timeout=15) -> dict:
    resp = await client.post(url, json=json_body, timeout=timeout)
    body = resp.json()
    if body.get("status") != "SUCCESS":
        raise ValueError(f"{url} -> {body.get('message', body)}")
    return body["data"]


def _bump_stat(channel: str, field: str, delta: int = 1):
    with SessionLocal() as s:
        row = s.get(LearningStatRow, channel) or LearningStatRow(key=channel, sent=0, responded=0, applied=0)
        setattr(row, field, (getattr(row, field) or 0) + delta)
        s.merge(row)
        s.commit()


async def _run_cycle(customer_id: str) -> dict:
    cycle_id = str(uuid.uuid4())
    async with httpx.AsyncClient() as client:
        # OBSERVE
        fv = await _get(client, f"{FEATURE_STORE_URL}/features/{customer_id}")
        features, freshness = fv["features"], fv["freshness"]
        gaps = [f["feature_name"] for f in freshness if not f["is_available"]]

        try:
            customer = await cbs.get_customer(customer_id)
            name = customer.get("name", customer_id)
        except Exception:
            name = customer_id

        scores = await _post(client, f"{MODEL_SERVICE_URL}/score/{customer_id}", json_body=None)

        try:
            last_event = await _get(client, f"{OUTREACH_URL}/last-sent/{customer_id}")
        except Exception:
            last_event = None
        days_since_last_outreach = None
        if last_event:
            last_dt = datetime.fromisoformat(last_event["sent_at"])
            days_since_last_outreach = (datetime.now(timezone.utc) - last_dt.astimezone(timezone.utc)).days

        # REASON
        context = {"features": features, "scores": scores, "gaps": gaps,
                   "days_since_last_outreach": days_since_last_outreach}
        trace = reasoner.reason(context)

        # DECIDE
        nba_payload = {
            "customer_id": customer_id, "name": name, "scores": scores,
            "foir": features.get("foir"), "bureau_score": features.get("bureau_score", 0),
            "days_since_last_outreach": days_since_last_outreach, "aa_gaps": gaps,
        }
        decision = await _post(client, f"{NBA_ENGINE_URL}/decide", json_body=nba_payload)

        # ACT
        action_type = decision["action_type"]
        offer_amount = (decision.get("offer") or {}).get("amount", 0)
        fraud = scores.get("fraud_score", 0.0)
        needs_hitl = (
            action_type in ("SEND_OUTREACH", "NOTIFY_RM")
            and (offer_amount > HITL_OFFER_THRESHOLD or HITL_FRAUD_BAND[0] <= fraud < HITL_FRAUD_BAND[1])
        )

        act_result = {}
        precomputed_audit_id = None
        if needs_hitl:
            trace.append(f"HITL guard triggered (offer Rs {offer_amount:,.0f} > {HITL_OFFER_THRESHOLD:,.0f} or fraud in review band) -> routed for human approval")
            action_type = "ROUTE_TO_REVIEW"

        if action_type == "ROUTE_TO_REVIEW":
            precomputed_audit_id = str(uuid.uuid4())
            hitl = await _post(client, f"{GOVERNANCE_URL}/hitl/enqueue", json_body={
                "audit_id": precomputed_audit_id, "customer_id": customer_id,
                "reason": decision.get("message_text", "routed for review"), "payload": decision,
            })
            act_result = {"hitl_id": hitl["hitl_id"]}
        elif action_type == "REQUEST_AA_CONSENT":
            consent = await _post(client, f"{FEATURE_STORE_URL}/consent/request/{customer_id}")
            act_result = {"consent_handle": consent["consent_handle"]}
        elif action_type in ("SEND_OUTREACH", "NOTIFY_RM"):
            channel = decision.get("channel") or "WHATSAPP"
            send_channel = "RM_CALL" if action_type == "NOTIFY_RM" else channel
            sent = await _post(client, f"{OUTREACH_URL}/send", json_body={
                "customer_id": customer_id, "channel": send_channel,
                "message_id": decision.get("message_id"), "message_text": decision.get("message_text"),
                "product": decision.get("product"), "talking_points": decision.get("reason_codes", []),
            })
            _bump_stat(send_channel, "sent")
            act_result = {"event_id": sent["event_id"]}
        else:
            act_result = {}

        # AUDIT
        snapshot = json.dumps({"features": features, "scores": scores}, sort_keys=True, default=str)
        snapshot_hash = hashlib.sha256(snapshot.encode()).hexdigest()[:24]
        audit_body = {
            "customer_id": customer_id, "cycle_id": cycle_id, "snapshot_hash": snapshot_hash,
            "model_versions": scores.get("model_versions", {}),
            "scores": {k: v for k, v in scores.items() if k not in ("reason_codes", "what_can_improve")},
            "reasoning_trace": trace, "decision": {**decision, "action_type": action_type, **act_result},
            "actor": "agent",
        }
        if precomputed_audit_id:
            audit_body["audit_id"] = precomputed_audit_id
        audit = await _post(client, f"{GOVERNANCE_URL}/audit", json_body=audit_body)

    with SessionLocal() as s:
        s.add(CycleRow(
            cycle_id=cycle_id, customer_id=customer_id, trace=trace,
            decision={**decision, "action_type": action_type, **act_result},
            audit_id=audit["audit_id"], created_at=datetime.now(timezone.utc).isoformat(),
        ))
        s.commit()

    return {
        "cycle_id": cycle_id, "customer_id": customer_id, "trace": trace,
        "decision": {**decision, "action_type": action_type, **act_result}, "audit_id": audit["audit_id"],
    }


@app.post("/agent/run/{customer_id}")
async def run(customer_id: str):
    try:
        result = await _run_cycle(customer_id)
    except Exception as e:
        return failure("ERR_AGENT_CYCLE", str(e), 502)
    return success(result)


@app.post("/agent/run-batch")
async def run_batch(request: Request):
    body = await request.json()
    customer_ids = body.get("customer_ids", [])
    results, errors = [], []
    for cid in customer_ids:
        try:
            results.append(await _run_cycle(cid))
        except Exception as e:
            errors.append({"customer_id": cid, "error": str(e)})
    counts: dict[str, int] = {}
    for r in results:
        at = r["decision"]["action_type"]
        counts[at] = counts.get(at, 0) + 1
    return success({"ran": len(results), "errors": errors, "action_counts": counts})


@app.post("/agent/feedback")
async def feedback(request: Request):
    body = await request.json()
    channel = body.get("channel", "WHATSAPP")
    outcome = body.get("outcome", "IGNORED")
    if outcome in ("CLICKED", "APPLIED", "APPROVED", "DISBURSED"):
        _bump_stat(channel, "responded")
    if outcome in ("APPLIED", "APPROVED", "DISBURSED"):
        _bump_stat(channel, "applied")
    return success({"recorded": True, "channel": channel, "outcome": outcome})


@app.get("/agent/learning-summary")
def learning_summary():
    with SessionLocal() as s:
        rows = s.execute(select(LearningStatRow)).scalars().all()
        summary = []
        for r in rows:
            response_rate = round(r.responded / r.sent, 4) if r.sent else 0.0
            apply_rate = round(r.applied / r.sent, 4) if r.sent else 0.0
            summary.append({
                "channel": r.key, "sent": r.sent, "responded": r.responded, "applied": r.applied,
                "response_rate": response_rate, "apply_rate": apply_rate,
            })
        return success({"channels": summary})


@app.get("/agent/activity")
def activity(customer_id: str | None = None, limit: int = 50):
    with SessionLocal() as s:
        stmt = select(CycleRow).order_by(CycleRow.created_at.desc()).limit(limit)
        if customer_id:
            stmt = stmt.where(CycleRow.customer_id == customer_id)
        rows = s.execute(stmt).scalars().all()
        return success({"cycles": [{
            "cycle_id": r.cycle_id, "customer_id": r.customer_id, "trace": r.trace,
            "decision": r.decision, "audit_id": r.audit_id, "created_at": r.created_at,
        } for r in rows]})
