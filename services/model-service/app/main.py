"""Training pipeline output is served here: propensities, approval,
fraud/EWS, affordability, CLV, best-channel, and per-score SHAP reason codes
with plain-English "what can improve" guidance.
"""
import json
import os
from datetime import datetime, timezone

import httpx
import joblib
import numpy as np
import pandas as pd
from fastapi import FastAPI
from pravritti_contracts.envelope import failure, success

from .advice import advice_for, human_label
from pravritti_contracts.cors import add_cors

ART_DIR = os.environ.get("ML_ARTIFACTS_DIR", "/data/artifacts")
FEATURE_STORE_URL = os.environ.get("FEATURE_STORE_URL", "http://feature-store:8000")

app = FastAPI(title="model-service")
add_cors(app)

CLASSIFIERS = ["propensity_pl", "propensity_hl", "propensity_lap", "propensity_bl", "approval", "fraud_ews"]
REGRESSORS = ["affordability", "clv"]
_ARTIFACTS: dict[str, dict] = {}
_DEFAULTS: dict = {}
_CHANNEL: dict | None = None


def _load():
    global _DEFAULTS, _CHANNEL
    for name in CLASSIFIERS + REGRESSORS:
        path = os.path.join(ART_DIR, f"{name}.joblib")
        if os.path.exists(path):
            _ARTIFACTS[name] = joblib.load(path)
    defaults_path = os.path.join(ART_DIR, "feature_defaults.json")
    if os.path.exists(defaults_path):
        with open(defaults_path) as f:
            _DEFAULTS = json.load(f)
    channel_path = os.path.join(ART_DIR, "channel_preference.joblib")
    if os.path.exists(channel_path):
        _CHANNEL = joblib.load(channel_path)


_load()


@app.get("/health")
def health():
    return {"status": "ok", "service": "model-service", "models_loaded": list(_ARTIFACTS.keys())}


@app.get("/models")
def models():
    registry_path = os.path.join(ART_DIR, "registry.json")
    if not os.path.exists(registry_path):
        return failure("ERR_NOT_FOUND", "registry.json not found — run ml/train.py", 404)
    with open(registry_path) as f:
        return success(json.load(f))


def _build_row(artifact: dict, features: dict) -> pd.DataFrame:
    feats, cat_cols = artifact["features"], artifact["cat_cols"]
    row = {}
    for f in feats:
        if f in features and features[f] is not None:
            row[f] = features[f]
        else:
            row[f] = _DEFAULTS.get(f, 0)
    X = pd.DataFrame([row])[feats]
    for c in cat_cols:
        X[c] = X[c].astype("category")
    X["salary_credit_flag"] = X["salary_credit_flag"].astype(int)
    return X


def _shap_reason_codes(name: str, artifact: dict, X: pd.DataFrame, top_n: int = 5) -> list[dict]:
    explainer = artifact.get("explainer")
    if explainer is None:
        return []
    try:
        shap_values = explainer.shap_values(X)
    except Exception:
        return []
    if isinstance(shap_values, list):
        shap_values = shap_values[-1]
    values = np.array(shap_values)[0]
    feats = artifact["features"]
    order = np.argsort(-np.abs(values))[:top_n]
    total_abs = np.sum(np.abs(values)) or 1.0
    codes = []
    for i in order:
        feat = feats[i]
        impact_pct = round(float(values[i]) / total_abs * 100, 1)
        codes.append({
            "feature": feat, "human_label": human_label(feat),
            "direction": "positive" if values[i] >= 0 else "negative",
            "impact_pct": impact_pct,
        })
    return codes


def _what_can_improve(reason_codes: list[dict], top_n: int = 2) -> list[dict]:
    negatives = [c for c in reason_codes if c["direction"] == "negative"]
    negatives.sort(key=lambda c: c["impact_pct"])
    hints = []
    for c in negatives[:top_n]:
        tip = advice_for(c["feature"])
        if tip:
            hints.append({"feature": c["feature"], "human_label": c["human_label"], "advice": tip})
    return hints


async def _fetch_features(customer_id: str) -> dict:
    async with httpx.AsyncClient() as client:
        resp = await client.get(f"{FEATURE_STORE_URL}/features/{customer_id}", timeout=10)
    body = resp.json()
    if body.get("status") != "SUCCESS":
        raise ValueError(body.get("message", "feature-store error"))
    return body["data"]["features"]


def _predict_all(features: dict) -> dict:
    result = {"model_versions": {}, "reason_codes": {}, "what_can_improve": {}}
    for name in CLASSIFIERS:
        artifact = _ARTIFACTS.get(name)
        if not artifact:
            continue
        X = _build_row(artifact, features)
        proba = float(artifact["model"].predict_proba(X)[:, 1][0])
        result[name] = proba
        result["model_versions"][name] = artifact["meta"].get("trained_at", "unknown")
        codes = _shap_reason_codes(name, artifact, X)
        result["reason_codes"][name] = codes
        result["what_can_improve"][name] = _what_can_improve(codes)

    for name in REGRESSORS:
        artifact = _ARTIFACTS.get(name)
        if not artifact:
            continue
        X = _build_row(artifact, features)
        pred = float(artifact["model"].predict(X)[0])
        result[name] = pred
        result["model_versions"][name] = artifact["meta"].get("trained_at", "unknown")
        codes = _shap_reason_codes(name, artifact, X)
        result["reason_codes"][name] = codes
        result["what_can_improve"][name] = _what_can_improve(codes)

    if _CHANNEL:
        occ_categories = ["pension", "salaried", "self_employed_business", "self_employed_professional"]
        occ = features.get("occupation", "salaried")
        occ_code = occ_categories.index(occ) if occ in occ_categories else 0
        hour = datetime.now(timezone.utc).hour
        Xc = pd.DataFrame([{"age": features.get("age", 35), "occupation": occ_code, "hour_of_day": hour}])
        pred = _CHANNEL["model"].predict(Xc)
        result["best_channel"] = _CHANNEL["label_encoder"].inverse_transform(pred)[0]
    else:
        result["best_channel"] = "WHATSAPP"

    return result


async def _score(customer_id: str):
    try:
        features = await _fetch_features(customer_id)
    except Exception as e:
        return failure("ERR_FEATURE_FETCH", str(e), 502)

    if not _ARTIFACTS:
        return failure("ERR_MODELS_NOT_LOADED", "no trained models found — run ml/train.py", 503)

    preds = _predict_all(features)
    bundle = {
        "customer_id": customer_id,
        "scored_at": datetime.now(timezone.utc).isoformat(),
        "model_versions": preds["model_versions"],
        "propensity_pl": preds.get("propensity_pl", 0.0),
        "propensity_hl": preds.get("propensity_hl", 0.0),
        "propensity_lap": preds.get("propensity_lap", 0.0),
        "propensity_bl": preds.get("propensity_bl", 0.0),
        "approval_probability": preds.get("approval", 0.0),
        "fraud_score": preds.get("fraud_ews", 0.0),
        "affordability_emi": preds.get("affordability", 0.0),
        "clv_36m": preds.get("clv", 0.0),
        "best_channel": preds.get("best_channel", "WHATSAPP"),
        "reason_codes": preds["reason_codes"],
        "what_can_improve": preds["what_can_improve"],
    }
    return success(bundle)


@app.post("/score/batch")
async def score_batch(customer_ids: list[str]):
    results = {}
    for cid in customer_ids:
        resp = await _score(cid)
        body = json.loads(bytes(resp.body).decode())
        if body.get("status") == "SUCCESS":
            results[cid] = body["data"]
    return success({"count": len(results), "scores": results})


@app.post("/score/{customer_id}")
async def score(customer_id: str):
    return await _score(customer_id)
