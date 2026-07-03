"""Mock eKYC / CKYC service. Deterministic success for seeded customers;
inject a failure via ?simulate=fail for demoing exception handling paths."""
import os

import pandas as pd
from fastapi import FastAPI, Request
from pravritti_contracts.envelope import failure, success
from pravritti_contracts.cors import add_cors

DATA_PATH = os.environ.get("CUSTOMER_DATA_PATH", "/data/artifacts/customers.csv")

app = FastAPI(title="sandbox-ekyc")
add_cors(app)
_df: pd.DataFrame | None = None


def _load_df() -> pd.DataFrame:
    global _df
    if _df is None:
        _df = pd.read_csv(DATA_PATH)
    return _df


@app.get("/health")
def health():
    return {"status": "ok", "service": "sandbox-ekyc"}


@app.post("/ckyc/search")
async def ckyc_search(request: Request, simulate: str | None = None):
    body = await request.json()
    customer_id = body.get("customer_id")
    df = _load_df()
    match = df[df["customer_id"] == customer_id]
    if simulate == "fail" or match.empty:
        return failure("ERR_CKYC_NOT_FOUND", f"no CKYC record for {customer_id}", 404)
    r = match.iloc[0]
    return success({"customerId": customer_id, "ckycNumber": f"CKYC{abs(hash(customer_id)) % 10**14:014d}", "name": r["name"]})


@app.post("/verify")
async def verify(request: Request, simulate: str | None = None):
    body = await request.json()
    customer_id = body.get("customer_id")
    df = _load_df()
    match = df[df["customer_id"] == customer_id]
    if simulate == "fail":
        return failure("ERR_EKYC_MISMATCH", "identity verification failed", 422)
    if match.empty:
        return failure("ERR_NOT_FOUND", f"no such customer {customer_id}", 404)
    return success({"customerId": customer_id, "verified": True, "method": "OTP_AADHAAR_XML"})
