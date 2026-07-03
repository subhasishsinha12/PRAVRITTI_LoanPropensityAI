"""Governance: model registry, append-only decision audit log, drift
monitor, fairness checks, HITL console, DPDP data-access log.
"""
import os
import uuid
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from fastapi import FastAPI, Request
from pravritti_contracts.cors import add_cors
from pravritti_contracts.envelope import failure, success
from sqlalchemy import select

from .db import (
    AuditRecord,
    DataAccessRecordRow,
    DriftResult,
    FairnessResult,
    HitlItem,
    ModelRegistryEntry,
    SessionLocal,
)

CUSTOMER_DATA_PATH = os.environ.get("CUSTOMER_DATA_PATH", "/data/artifacts/customers.csv")
DRIFT_FEATURES = [
    "bureau_score", "monthly_income", "utilization_ratio", "existing_emi_outflow", "age",
    "avg_monthly_balance", "enquiries_6m", "dpd_max_12m", "balance_volatility", "tenure_months",
]

app = FastAPI(title="governance")
add_cors(app)
_df: pd.DataFrame | None = None


def _load_df() -> pd.DataFrame:
    global _df
    if _df is None:
        _df = pd.read_csv(CUSTOMER_DATA_PATH)
    return _df


@app.get("/health")
def health():
    return {"status": "ok", "service": "governance"}


# ---------------------------------------------------------------- registry
@app.post("/registry/bulk")
async def registry_bulk(request: Request):
    body = await request.json()
    trained_at, data_hash = body.get("trained_at", ""), body.get("data_hash", "")
    with SessionLocal() as s:
        for m in body.get("models", []):
            entry = s.get(ModelRegistryEntry, m["model"]) or ModelRegistryEntry(model=m["model"])
            entry.metric, entry.value, entry.gate, entry.status = m["metric"], m["value"], m["gate"], m["status"]
            entry.data_hash, entry.trained_at = data_hash, trained_at
            s.merge(entry)
        s.commit()
    return success({"registered": len(body.get("models", []))})


@app.get("/registry")
def get_registry():
    with SessionLocal() as s:
        rows = s.execute(select(ModelRegistryEntry)).scalars().all()
        return success({
            "models": [{
                "model": r.model, "metric": r.metric, "value": r.value, "gate": r.gate,
                "status": r.status, "data_hash": r.data_hash, "trained_at": r.trained_at,
                "registry_status": r.registry_status,
            } for r in rows]
        })


# ------------------------------------------------------------------ audit
@app.post("/audit")
async def create_audit(request: Request):
    body = await request.json()
    audit_id = body.get("audit_id") or str(uuid.uuid4())
    with SessionLocal() as s:
        row = AuditRecord(
            audit_id=audit_id, customer_id=body["customer_id"], cycle_id=body.get("cycle_id", ""),
            snapshot_hash=body.get("snapshot_hash", ""), model_versions=body.get("model_versions", {}),
            scores=body.get("scores", {}), reasoning_trace=body.get("reasoning_trace", []),
            decision=body.get("decision", {}), actor=body.get("actor", "agent"),
            override=body.get("override"), created_at=datetime.now(timezone.utc).isoformat(),
        )
        s.add(row)
        s.commit()
    return success({"audit_id": audit_id})


def _audit_dict(r: AuditRecord) -> dict:
    return {
        "audit_id": r.audit_id, "customer_id": r.customer_id, "cycle_id": r.cycle_id,
        "snapshot_hash": r.snapshot_hash, "model_versions": r.model_versions, "scores": r.scores,
        "reasoning_trace": r.reasoning_trace, "decision": r.decision, "actor": r.actor,
        "override": r.override, "created_at": r.created_at,
    }


@app.get("/audit")
def list_audit(customer_id: str | None = None, limit: int = 100):
    with SessionLocal() as s:
        stmt = select(AuditRecord).order_by(AuditRecord.created_at.desc()).limit(limit)
        if customer_id:
            stmt = stmt.where(AuditRecord.customer_id == customer_id)
        rows = s.execute(stmt).scalars().all()
        return success({"records": [_audit_dict(r) for r in rows]})


@app.get("/audit/{audit_id}")
def get_audit(audit_id: str):
    with SessionLocal() as s:
        row = s.get(AuditRecord, audit_id)
        if not row:
            return failure("ERR_NOT_FOUND", "audit record not found", 404)
        return success(_audit_dict(row))


# ------------------------------------------------------------- data access
@app.post("/data-access")
async def create_data_access(request: Request):
    body = await request.json()
    with SessionLocal() as s:
        row = DataAccessRecordRow(
            access_id=body.get("access_id", str(uuid.uuid4())), customer_id=body["customer_id"],
            source=body["source"], purpose=body.get("purpose", ""), consent_id=body.get("consent_id"),
            accessed_at=body.get("accessed_at", datetime.now(timezone.utc).isoformat()),
        )
        s.add(row)
        s.commit()
    return success({"logged": True})


@app.get("/data-access")
def list_data_access(customer_id: str | None = None, limit: int = 200):
    with SessionLocal() as s:
        stmt = select(DataAccessRecordRow).order_by(DataAccessRecordRow.accessed_at.desc()).limit(limit)
        if customer_id:
            stmt = stmt.where(DataAccessRecordRow.customer_id == customer_id)
        rows = s.execute(stmt).scalars().all()
        return success({"records": [{
            "access_id": r.access_id, "customer_id": r.customer_id, "source": r.source,
            "purpose": r.purpose, "consent_id": r.consent_id, "accessed_at": r.accessed_at,
        } for r in rows]})


# ------------------------------------------------------------------- HITL
@app.post("/hitl/enqueue")
async def hitl_enqueue(request: Request):
    body = await request.json()
    hitl_id = str(uuid.uuid4())
    with SessionLocal() as s:
        row = HitlItem(
            hitl_id=hitl_id, audit_id=body["audit_id"], customer_id=body["customer_id"],
            reason=body.get("reason", ""), payload=body.get("payload", {}), status="PENDING",
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        s.add(row)
        s.commit()
    return success({"hitl_id": hitl_id})


def _hitl_dict(r: HitlItem) -> dict:
    return {
        "hitl_id": r.hitl_id, "audit_id": r.audit_id, "customer_id": r.customer_id, "reason": r.reason,
        "payload": r.payload, "status": r.status, "actor": r.actor, "comment": r.comment,
        "created_at": r.created_at, "resolved_at": r.resolved_at,
    }


@app.get("/hitl/queue")
def hitl_queue(status: str | None = "PENDING"):
    with SessionLocal() as s:
        stmt = select(HitlItem).order_by(HitlItem.created_at.desc())
        if status:
            stmt = stmt.where(HitlItem.status == status)
        rows = s.execute(stmt).scalars().all()
        return success({"items": [_hitl_dict(r) for r in rows]})


@app.post("/hitl/{hitl_id}/{action}")
async def hitl_resolve(hitl_id: str, action: str, request: Request):
    if action not in ("approve", "modify", "reject"):
        return failure("ERR_BAD_REQUEST", "action must be approve|modify|reject", 400)
    body = await request.json()
    comment = body.get("comment")
    if not comment:
        return failure("ERR_BAD_REQUEST", "comment is mandatory for HITL decisions", 400)
    actor = body.get("actor", "compliance-officer")
    with SessionLocal() as s:
        item = s.get(HitlItem, hitl_id)
        if not item:
            return failure("ERR_NOT_FOUND", "HITL item not found", 404)
        item.status = {"approve": "APPROVED", "modify": "MODIFIED", "reject": "REJECTED"}[action]
        item.actor, item.comment = actor, comment
        item.resolved_at = datetime.now(timezone.utc).isoformat()
        s.merge(item)

        audit_row = s.get(AuditRecord, item.audit_id)
        if audit_row:
            audit_row.override = {
                "override_id": str(uuid.uuid4()), "action": action, "actor": actor,
                "comment": comment, "created_at": item.resolved_at,
            }
            s.merge(audit_row)
        s.commit()
        return success(_hitl_dict(item))


# ------------------------------------------------------------------ drift
def _psi(expected: pd.Series, actual: pd.Series, buckets: int = 10) -> float:
    quantiles = np.linspace(0, 1, buckets + 1)
    breakpoints = np.unique(expected.quantile(quantiles).values)
    if len(breakpoints) < 3:
        return 0.0
    e_counts = np.histogram(expected, bins=breakpoints)[0] / len(expected)
    a_counts = np.histogram(actual, bins=breakpoints)[0] / len(actual)
    e_counts = np.clip(e_counts, 1e-4, None)
    a_counts = np.clip(a_counts, 1e-4, None)
    return float(np.sum((a_counts - e_counts) * np.log(a_counts / e_counts)))


@app.post("/drift/run")
async def drift_run(request: Request):
    body = await request.json() if request.headers.get("content-length", "0") != "0" else {}
    inject_shift = bool(body.get("inject_shift", False))

    df = _load_df()
    baseline = df.sample(frac=0.5, random_state=1)
    current = df.drop(baseline.index).sample(frac=1.0, random_state=2)
    if inject_shift:
        current = current.copy()
        current["bureau_score"] = current["bureau_score"] - 30
        current["utilization_ratio"] = np.clip(current["utilization_ratio"] + 0.08, 0, 1)
        current["existing_emi_outflow"] = current["existing_emi_outflow"] * 1.15

    psi_by_feature = {f: round(_psi(baseline[f], current[f]), 4) for f in DRIFT_FEATURES}
    score_psi = round(_psi(baseline["bureau_score"], current["bureau_score"]), 4)
    max_psi = max(max(psi_by_feature.values()), score_psi)
    status = "GREEN" if max_psi < 0.1 else ("AMBER" if max_psi < 0.25 else "RED")

    run_id = str(uuid.uuid4())
    with SessionLocal() as s:
        s.add(DriftResult(run_id=run_id, status=status, psi_by_feature=psi_by_feature,
                           score_psi=score_psi, created_at=datetime.now(timezone.utc).isoformat()))
        s.commit()
    return success({"run_id": run_id, "status": status, "psi_by_feature": psi_by_feature, "score_psi": score_psi})


@app.get("/drift/latest")
def drift_latest():
    with SessionLocal() as s:
        row = s.execute(select(DriftResult).order_by(DriftResult.created_at.desc())).scalars().first()
        if not row:
            return success(None)
        return success({
            "run_id": row.run_id, "status": row.status, "psi_by_feature": row.psi_by_feature,
            "score_psi": row.score_psi, "created_at": row.created_at,
        })


# --------------------------------------------------------------- fairness
AGE_BANDS = [(0, 30), (30, 45), (45, 60), (200, 999)]


def _age_band_label(age: int) -> str:
    if age < 30:
        return "<30"
    if age < 45:
        return "30-44"
    if age < 60:
        return "45-59"
    return "60+"


@app.post("/fairness/run")
def fairness_run():
    df = _load_df().copy()
    df["age_band"] = df["age"].apply(_age_band_label)

    def parity(group_col: str) -> dict:
        rates = df.groupby(group_col)["approved"].mean().to_dict()
        offer_rates = df.groupby(group_col)["applied_any"].mean().to_dict()
        max_rate = max(rates.values()) or 1e-9
        max_offer = max(offer_rates.values()) or 1e-9
        di_ratios = {k: round(v / max_rate, 3) for k, v in rates.items()}
        offer_di_ratios = {k: round(v / max_offer, 3) for k, v in offer_rates.items()}
        flagged = [k for k, v in di_ratios.items() if v < 0.80] + [k for k, v in offer_di_ratios.items() if v < 0.80]
        return {
            "approval_rate": {k: round(v, 4) for k, v in rates.items()},
            "offer_rate": {k: round(v, 4) for k, v in offer_rates.items()},
            "disparate_impact_ratio": di_ratios,
            "offer_disparate_impact_ratio": offer_di_ratios,
            "flagged_groups": sorted(set(flagged)),
        }

    results = {"gender": parity("gender"), "age_band": parity("age_band")}
    run_id = str(uuid.uuid4())
    with SessionLocal() as s:
        s.add(FairnessResult(run_id=run_id, results=results, created_at=datetime.now(timezone.utc).isoformat()))
        s.commit()
    return success({"run_id": run_id, "results": results})


@app.get("/fairness/latest")
def fairness_latest():
    with SessionLocal() as s:
        row = s.execute(select(FairnessResult).order_by(FairnessResult.created_at.desc())).scalars().first()
        if not row:
            return success(None)
        return success({"run_id": row.run_id, "results": row.results, "created_at": row.created_at})
