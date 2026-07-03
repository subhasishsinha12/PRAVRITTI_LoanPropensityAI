"""Mock credit bureau. Bearer-auth protected; returns score/tradelines/dpd
history synthesised alongside the rest of the customer panel."""
import os

import pandas as pd
from fastapi import FastAPI, Header, HTTPException, Request
from pravritti_contracts.envelope import failure, success
from pravritti_contracts.cors import add_cors

DATA_PATH = os.environ.get("CUSTOMER_DATA_PATH", "/data/artifacts/customers.csv")
BEARER_TOKEN = os.environ.get("BUREAU_TOKEN", "pravritti-bureau-demo-token")

app = FastAPI(title="sandbox-bureau")
add_cors(app)
_df: pd.DataFrame | None = None


def _load_df() -> pd.DataFrame:
    global _df
    if _df is None:
        _df = pd.read_csv(DATA_PATH)
    return _df


@app.get("/health")
def health():
    return {"status": "ok", "service": "sandbox-bureau"}


@app.post("/credit-report")
async def credit_report(request: Request, authorization: str | None = Header(default=None)):
    if authorization != f"Bearer {BEARER_TOKEN}":
        return failure("ERR_AUTH_401", "invalid bearer token", 401)
    body = await request.json()
    customer_id = body.get("customer_id")
    df = _load_df()
    match = df[df["customer_id"] == customer_id]
    if match.empty:
        return failure("ERR_NOT_FOUND", f"no bureau record for {customer_id}", 404)
    r = match.iloc[0]
    return success({
        "customerId": customer_id,
        "score": int(r["bureau_score"]),
        "enquiries6m": int(r["enquiries_6m"]),
        "activeLoans": int(r["active_loans"]),
        "utilizationRatio": float(r["utilization_ratio"]),
        "dpdMax12m": int(r["dpd_max_12m"]),
        "vintageMonths": int(r["vintage_months"]),
        "tradelines": [
            {"type": p, "status": "ACTIVE"} for p in str(r.get("products_held", "")).split(",") if p
        ],
    })
