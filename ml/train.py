"""Trains all five PRAVRITTI model families + the channel-preference model,
persists model + SHAP TreeExplainer + feature list + metadata to ml/artifacts/,
and registers each in the governance model registry (best-effort HTTP call;
falls back to a local registry.json if governance isn't reachable).

Run: python ml/train.py
"""
from __future__ import annotations

import hashlib
import json
import os
import sys
import warnings
from datetime import datetime, timezone

import joblib
import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.metrics import r2_score, roc_auc_score
from sklearn.model_selection import train_test_split

warnings.filterwarnings("ignore")

ART_DIR = os.path.join(os.path.dirname(__file__), "artifacts")
GOVERNANCE_URL = os.environ.get("GOVERNANCE_URL", "http://localhost:8060")

FEATURE_COLS = [
    "age", "monthly_income", "tenure_months", "avg_monthly_balance",
    "salary_credit_flag", "salary_credit_regularity", "recent_salary_increase_pct",
    "bureau_score", "enquiries_6m", "active_loans", "utilization_ratio",
    "dpd_max_12m", "vintage_months",
    "app_logins_30d", "loan_page_views_30d", "emi_calculator_uses_30d",
    "campaign_clicks_90d", "branch_visits_90d",
    "monthly_credits_avg", "monthly_debits_avg", "bounce_count_6m",
    "existing_emi_outflow", "discretionary_spend_ratio", "balance_volatility",
]
CAT_COLS = ["occupation", "gender", "city"]


def ks_statistic(y_true, y_score) -> float:
    order = np.argsort(y_score)
    y_true = np.array(y_true)[order]
    n_pos, n_neg = y_true.sum(), len(y_true) - y_true.sum()
    if n_pos == 0 or n_neg == 0:
        return 0.0
    cum_pos = np.cumsum(y_true) / n_pos
    cum_neg = np.cumsum(1 - y_true) / n_neg
    return float(np.max(np.abs(cum_pos - cum_neg)))


def file_hash(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        h.update(f.read())
    return h.hexdigest()[:16]


def prep_frame(df: pd.DataFrame) -> pd.DataFrame:
    X = df[FEATURE_COLS + CAT_COLS].copy()
    for c in CAT_COLS:
        X[c] = X[c].astype("category")
    X["salary_credit_flag"] = X["salary_credit_flag"].astype(int)
    return X


def train_classifier(name: str, df: pd.DataFrame, target: str, gate_auc: float,
                      gate_ks: float | None, mask: pd.Series | None = None, metrics_table=None):
    sub = df if mask is None else df[mask]
    X = prep_frame(sub)
    y = sub[target].astype(int)
    if y.nunique() < 2 or y.sum() < 10:
        print(f"[{name}] insufficient positive class, skipping gate check")
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=54, stratify=y if y.nunique() > 1 else None
    )
    model = LGBMClassifier(
        n_estimators=250, learning_rate=0.05, num_leaves=31, max_depth=-1,
        subsample=0.85, colsample_bytree=0.85, random_state=54, verbose=-1,
    )
    model.fit(X_train, y_train, categorical_feature=CAT_COLS)
    proba = model.predict_proba(X_test)[:, 1]
    auc = roc_auc_score(y_test, proba) if y_test.nunique() > 1 else float("nan")
    ks = ks_statistic(y_test, proba)
    passed_auc = auc >= gate_auc if not np.isnan(auc) else False
    passed_ks = (ks >= gate_ks) if gate_ks is not None else True
    status = "PASS" if (passed_auc and passed_ks) else "FAIL"
    print(f"[{name}] AUC={auc:.3f} (gate {gate_auc}) KS={ks:.3f} status={status}")
    if metrics_table is not None:
        metrics_table.append({"model": name, "metric": "ROC-AUC", "value": round(float(auc), 4),
                               "gate": gate_auc, "status": status})
    save_artifact(name, model, X.columns.tolist(), {
        "target": target, "roc_auc": float(auc), "ks": float(ks),
        "trained_at": datetime.now(timezone.utc).isoformat(), "n_train": len(X_train),
    })
    return model


def train_regressor(name: str, df: pd.DataFrame, target: str, gate_r2: float, metrics_table=None):
    X = prep_frame(df)
    y = df[target].astype(float)
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=54)
    model = LGBMRegressor(
        n_estimators=300, learning_rate=0.05, num_leaves=31,
        subsample=0.85, colsample_bytree=0.85, random_state=54, verbose=-1,
    )
    model.fit(X_train, y_train, categorical_feature=CAT_COLS)
    pred = model.predict(X_test)
    r2 = r2_score(y_test, pred)
    status = "PASS" if r2 >= gate_r2 else "FAIL"
    print(f"[{name}] R2={r2:.3f} (gate {gate_r2}) status={status}")
    if metrics_table is not None:
        metrics_table.append({"model": name, "metric": "R2", "value": round(float(r2), 4),
                               "gate": gate_r2, "status": status})
    save_artifact(name, model, X.columns.tolist(), {
        "target": target, "r2": float(r2),
        "trained_at": datetime.now(timezone.utc).isoformat(), "n_train": len(X_train),
    })
    return model


def train_channel_model(interactions: pd.DataFrame, metrics_table=None):
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.preprocessing import LabelEncoder

    df = interactions.copy()
    df["occupation"] = df["occupation"].astype("category").cat.codes
    X = df[["age", "occupation", "hour_of_day"]]
    resp = df[df["responded"] == 1]
    best_channel = (
        resp.groupby("customer_id")["channel"]
        .agg(lambda s: s.value_counts().idxmax())
        .reindex(df["customer_id"].unique())
    )
    merged = df.drop_duplicates("customer_id").merge(
        best_channel.rename("best_channel"), left_on="customer_id", right_index=True
    )
    merged["best_channel"] = merged["best_channel"].fillna("WHATSAPP")
    le = LabelEncoder()
    y = le.fit_transform(merged["best_channel"])
    X = merged[["age", "occupation", "hour_of_day"]]
    X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=54)
    model = RandomForestClassifier(n_estimators=200, max_depth=8, random_state=54)
    model.fit(X_train, y_train)
    acc = model.score(X_test, y_test)
    status = "PASS" if acc >= 0.45 else "FAIL"
    print(f"[channel_preference] top1_acc={acc:.3f} (gate 0.45) status={status}")
    if metrics_table is not None:
        metrics_table.append({"model": "channel_preference", "metric": "top1_acc",
                               "value": round(float(acc), 4), "gate": 0.45, "status": status})
    joblib.dump({"model": model, "label_encoder": le, "features": ["age", "occupation", "hour_of_day"]},
                os.path.join(ART_DIR, "channel_preference.joblib"))
    return model


def save_artifact(name: str, model, feature_names: list[str], meta: dict):
    import shap
    try:
        explainer = shap.TreeExplainer(model)
    except Exception:
        explainer = None
    joblib.dump({
        "model": model, "explainer": explainer, "features": feature_names,
        "cat_cols": CAT_COLS, "meta": meta,
    }, os.path.join(ART_DIR, f"{name}.joblib"))


def register_models(metrics_table: list[dict], data_hash: str):
    registry = {
        "trained_at": datetime.now(timezone.utc).isoformat(),
        "data_hash": data_hash,
        "models": metrics_table,
    }
    with open(os.path.join(ART_DIR, "registry.json"), "w") as f:
        json.dump(registry, f, indent=2)
    try:
        import httpx
        httpx.post(f"{GOVERNANCE_URL}/registry/bulk", json=registry, timeout=3)
    except Exception:
        pass


def print_metrics_table(rows: list[dict]):
    print("\n" + "=" * 70)
    print(f"{'MODEL':<22}{'METRIC':<10}{'VALUE':<10}{'GATE':<10}{'STATUS'}")
    print("-" * 70)
    all_pass = True
    for r in rows:
        print(f"{r['model']:<22}{r['metric']:<10}{r['value']:<10}{r['gate']:<10}{r['status']}")
        all_pass &= r["status"] == "PASS"
    print("=" * 70)
    print("ALL GATES GREEN" if all_pass else "SOME GATES FAILED")


def main():
    os.makedirs(ART_DIR, exist_ok=True)
    customers_path = os.path.join(ART_DIR, "customers.csv")
    interactions_path = os.path.join(ART_DIR, "interactions.csv")
    if not os.path.exists(customers_path):
        print("customers.csv not found — run ml/synth/generate.py first", file=sys.stderr)
        sys.exit(1)

    df = pd.read_csv(customers_path)
    interactions = pd.read_csv(interactions_path)
    data_hash = file_hash(customers_path)

    metrics: list[dict] = []

    train_classifier("propensity_pl", df, "applied_pl", gate_auc=0.78, gate_ks=0.40, metrics_table=metrics)
    train_classifier("propensity_hl", df, "applied_hl", gate_auc=0.78, gate_ks=None, metrics_table=metrics)
    train_classifier("propensity_lap", df, "applied_lap", gate_auc=0.78, gate_ks=None, metrics_table=metrics)
    train_classifier("propensity_bl", df, "applied_bl", gate_auc=0.78, gate_ks=None, metrics_table=metrics)

    applied_mask = df["applied_any"] == 1
    train_classifier("approval", df, "approved", gate_auc=0.75, gate_ks=None, mask=applied_mask, metrics_table=metrics)

    train_classifier("fraud_ews", df, "fraud_flag", gate_auc=0.80, gate_ks=None, metrics_table=metrics)

    train_regressor("affordability", df, "affordability_emi", gate_r2=0.70, metrics_table=metrics)
    train_regressor("clv", df, "clv_36m", gate_r2=0.65, metrics_table=metrics)

    train_channel_model(interactions, metrics_table=metrics)

    defaults = {}
    for c in FEATURE_COLS:
        defaults[c] = float(df[c].median()) if pd.api.types.is_numeric_dtype(df[c]) else df[c].mode()[0]
    for c in CAT_COLS:
        defaults[c] = df[c].mode()[0]
    with open(os.path.join(ART_DIR, "feature_defaults.json"), "w") as f:
        json.dump(defaults, f, indent=2)

    register_models(metrics, data_hash)
    print_metrics_table(metrics)


if __name__ == "__main__":
    main()
