"""Mock IDBI-style API-Banking portal.

Endpoint shapes are representative of Indian bank API-banking developer
portals; IDBI-specific specs are not public. The adapter contract
(shared.contracts.adapters.CBSAdapter) is the stable surface consumed by
feature-store/agent-core — this sandbox is disposable and can be swapped for
a real bank gateway without touching any caller.
"""
import os
import time
import uuid

import pandas as pd
from fastapi import FastAPI, Header, HTTPException, Request
from pravritti_contracts.cors import add_cors
from pravritti_contracts.envelope import failure, success

DATA_PATH = os.environ.get("CUSTOMER_DATA_PATH", "/data/artifacts/customers.csv")
CLIENT_ID = os.environ.get("CBS_CLIENT_ID", "pravritti-demo-client")
CLIENT_SECRET = os.environ.get("CBS_CLIENT_SECRET", "pravritti-demo-secret")
TOKEN_TTL_SECONDS = 900

app = FastAPI(title="sandbox-cbs")
add_cors(app)
_tokens: dict[str, float] = {}
_df: pd.DataFrame | None = None


def _load_df() -> pd.DataFrame:
    global _df
    if _df is None:
        _df = pd.read_csv(DATA_PATH)
    return _df


@app.get("/health")
def health():
    return {"status": "ok", "service": "sandbox-cbs"}


@app.post("/oauth2/token")
async def oauth2_token(request: Request):
    form = await request.form()
    grant_type = form.get("grant_type")
    client_id = form.get("client_id")
    client_secret = form.get("client_secret")
    if grant_type != "client_credentials":
        return failure("ERR_UNSUPPORTED_GRANT", "only client_credentials supported", 400)
    if client_id != CLIENT_ID or client_secret != CLIENT_SECRET:
        return failure("ERR_AUTH_401", "invalid client credentials", 401)
    token = uuid.uuid4().hex
    _tokens[token] = time.time() + TOKEN_TTL_SECONDS
    return success({
        "access_token": token, "token_type": "Bearer", "expires_in": TOKEN_TTL_SECONDS,
    })


def _check_auth(authorization: str | None):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail="ERR_AUTH_401")
    token = authorization.split(" ", 1)[1]
    exp = _tokens.get(token)
    if not exp or exp < time.time():
        raise HTTPException(status_code=401, detail="ERR_AUTH_401")


def _row(customer_id: str) -> dict:
    df = _load_df()
    match = df[df["customer_id"] == customer_id]
    if match.empty:
        raise HTTPException(status_code=404, detail="ERR_NOT_FOUND")
    return match.iloc[0].to_dict()


@app.get("/api/v1/customers")
def list_customers(limit: int = 50, offset: int = 0, q: str | None = None):
    df = _load_df()
    if q:
        mask = df["customer_id"].str.contains(q, case=False) | df["name"].str.contains(q, case=False)
        df = df[mask]
    page = df.iloc[offset:offset + limit]
    customers = [
        {"customerId": r["customer_id"], "name": r["name"], "city": r["city"],
         "occupation": r["occupation"], "age": int(r["age"])}
        for _, r in page.iterrows()
    ]
    return success({"customers": customers, "total": len(df)})


@app.get("/api/v1/customers/{customer_id}")
def get_customer(customer_id: str, authorization: str | None = Header(default=None)):
    try:
        _check_auth(authorization)
    except HTTPException as e:
        return failure("ERR_AUTH_401", "unauthorized", 401)
    try:
        r = _row(customer_id)
    except HTTPException:
        return failure("ERR_NOT_FOUND", f"no such customer {customer_id}", 404)
    return success({
        "customerId": r["customer_id"], "name": r["name"], "age": int(r["age"]),
        "gender": r["gender"], "city": r["city"], "occupation": r["occupation"],
        "kycStatus": "VERIFIED",
        "monthlyIncome": float(r["monthly_income"]),
        "tenureMonths": int(r["tenure_months"]),
        "productsHeld": str(r["products_held"]).split(","),
        "avgMonthlyBalance": float(r["avg_monthly_balance"]),
        "salaryCreditFlag": bool(r["salary_credit_flag"]),
        "salaryCreditRegularity": float(r["salary_credit_regularity"]),
        "recentSalaryIncreasePct": float(r["recent_salary_increase_pct"]),
        "appLogins30d": int(r["app_logins_30d"]),
        "loanPageViews30d": int(r["loan_page_views_30d"]),
        "emiCalculatorUses30d": int(r["emi_calculator_uses_30d"]),
        "campaignClicks90d": int(r["campaign_clicks_90d"]),
        "branchVisits90d": int(r["branch_visits_90d"]),
    })


@app.get("/api/v1/accounts/{customer_id}")
def get_accounts(customer_id: str, authorization: str | None = Header(default=None)):
    try:
        _check_auth(authorization)
    except HTTPException:
        return failure("ERR_AUTH_401", "unauthorized", 401)
    try:
        r = _row(customer_id)
    except HTTPException:
        return failure("ERR_NOT_FOUND", f"no such customer {customer_id}", 404)
    products = str(r["products_held"]).split(",")
    accounts = [
        {
            "accountId": f"{customer_id}-{p}",
            "productType": p,
            "balance": round(float(r["avg_monthly_balance"]) * (1.0 if p in ("SB", "CA") else 0.3), 2),
            "status": "ACTIVE",
        }
        for p in products
    ]
    return success({"customerId": customer_id, "accounts": accounts})


@app.get("/api/v1/accounts/{customer_id}/transactions")
def get_transactions(customer_id: str, months: int = 6, authorization: str | None = Header(default=None)):
    try:
        _check_auth(authorization)
    except HTTPException:
        return failure("ERR_AUTH_401", "unauthorized", 401)
    try:
        r = _row(customer_id)
    except HTTPException:
        return failure("ERR_NOT_FOUND", f"no such customer {customer_id}", 404)

    txns = []
    credits = float(r["monthly_credits_avg"])
    debits = float(r["monthly_debits_avg"])
    for m in range(months):
        txns.append({"month": m + 1, "type": "CREDIT", "description": "SALARY/CREDIT", "amount": round(credits, 2)})
        txns.append({"month": m + 1, "type": "DEBIT", "description": "AGGREGATE DEBITS", "amount": round(debits, 2)})
    return success({
        "customerId": customer_id, "months": months, "transactions": txns,
        "bounceCount6m": int(r["bounce_count_6m"]),
    })


@app.post("/api/v1/notifications/rm")
async def notify_rm(request: Request, authorization: str | None = Header(default=None)):
    try:
        _check_auth(authorization)
    except HTTPException:
        return failure("ERR_AUTH_401", "unauthorized", 401)
    body = await request.json()
    return success({"notificationId": str(uuid.uuid4()), "received": True, "payload": body})
