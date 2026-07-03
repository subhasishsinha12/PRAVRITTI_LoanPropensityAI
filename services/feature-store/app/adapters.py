"""Concrete adapter implementations for the sandbox integrations. Each reads
its base URL + credentials from env vars — a production adapter is a new
class with the same shape, zero changes to callers (see root README
"Path to Production").
"""
import os
import time

import httpx
from pravritti_contracts.exceptions import (
    ConsentInactiveError,
    UpstreamAuthError,
    UpstreamUnavailableError,
)


class CBSAdapterImpl:
    def __init__(self):
        self.base_url = os.environ.get("CBS_BASE_URL", "http://sandbox-cbs:8000")
        self.client_id = os.environ.get("CBS_CLIENT_ID", "pravritti-demo-client")
        self.client_secret = os.environ.get("CBS_CLIENT_SECRET", "pravritti-demo-secret")
        self._token: str | None = None
        self._token_exp: float = 0

    async def _get_token(self) -> str:
        if self._token and self._token_exp > time.time() + 5:
            return self._token
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/oauth2/token",
                data={"grant_type": "client_credentials", "client_id": self.client_id,
                      "client_secret": self.client_secret},
                timeout=5,
            )
        body = resp.json()
        if body.get("status") != "SUCCESS":
            raise UpstreamAuthError("cbs", body.get("message", "token request failed"))
        self._token = body["data"]["access_token"]
        self._token_exp = time.time() + body["data"]["expires_in"]
        return self._token

    async def _get(self, path: str) -> dict:
        token = await self._get_token()
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.get(f"{self.base_url}{path}", headers={"Authorization": f"Bearer {token}"}, timeout=5)
        except httpx.RequestError as e:
            raise UpstreamUnavailableError("cbs", str(e))
        body = resp.json()
        if body.get("status") != "SUCCESS":
            raise UpstreamAuthError("cbs", body.get("message", "request failed"))
        return body["data"]

    async def get_customer(self, customer_id: str) -> dict:
        return await self._get(f"/api/v1/customers/{customer_id}")

    async def get_accounts(self, customer_id: str) -> dict:
        return await self._get(f"/api/v1/accounts/{customer_id}")

    async def get_transactions(self, customer_id: str, months: int = 6) -> dict:
        return await self._get(f"/api/v1/accounts/{customer_id}/transactions?months={months}")

    async def notify_rm(self, customer_id: str, talking_points: list[str]) -> dict:
        token = await self._get_token()
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/api/v1/notifications/rm",
                json={"customerId": customer_id, "talkingPoints": talking_points},
                headers={"Authorization": f"Bearer {token}"}, timeout=5,
            )
        return resp.json().get("data", {})


class AAAdapterImpl:
    def __init__(self):
        self.base_url = os.environ.get("AA_BASE_URL", "http://sandbox-aa:8000")

    async def request_consent(self, customer_id: str, customer_vua: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/Consent",
                json={"customer_id": customer_id, "customer_vua": customer_vua,
                      "purpose": {"code": "103", "text": "Loan underwriting"}, "fi_types": ["DEPOSIT"]},
                timeout=5,
            )
        return resp.json()["data"]

    async def approve_consent(self, handle: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.base_url}/Consent/{handle}/approve", timeout=5)
        return resp.json()["data"]

    async def revoke_consent(self, consent_ident: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.base_url}/Consent/{consent_ident}/revoke", timeout=5)
        return resp.json()["data"]

    async def get_consent_status(self, consent_ident: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.base_url}/Consent/{consent_ident}", timeout=5)
        body = resp.json()
        if body.get("status") != "SUCCESS":
            return {"status": "NONE"}
        return body["data"]

    async def fetch_fi_data(self, customer_id: str, consent_ident: str) -> dict:
        async with httpx.AsyncClient() as client:
            req = await client.post(
                f"{self.base_url}/FI/request",
                json={"customer_id": customer_id, "consent_id": consent_ident}, timeout=5,
            )
        req_body = req.json()
        if req_body.get("status") != "SUCCESS":
            raise ConsentInactiveError(customer_id, req_body.get("message", "consent not active"))
        session_id = req_body["data"]["sessionId"]
        async with httpx.AsyncClient() as client:
            resp = await client.get(f"{self.base_url}/FI/fetch/{session_id}", timeout=5)
        body = resp.json()
        if body.get("status") != "SUCCESS":
            raise ConsentInactiveError(customer_id, body.get("message", "FI fetch failed"))
        return body["data"]["fiData"]


class BureauAdapterImpl:
    def __init__(self):
        self.base_url = os.environ.get("BUREAU_BASE_URL", "http://sandbox-bureau:8000")
        self.token = os.environ.get("BUREAU_TOKEN", "pravritti-bureau-demo-token")

    async def get_credit_report(self, customer_id: str) -> dict:
        try:
            async with httpx.AsyncClient() as client:
                resp = await client.post(
                    f"{self.base_url}/credit-report", json={"customer_id": customer_id},
                    headers={"Authorization": f"Bearer {self.token}"}, timeout=5,
                )
        except httpx.RequestError as e:
            raise UpstreamUnavailableError("bureau", str(e))
        body = resp.json()
        if body.get("status") != "SUCCESS":
            raise UpstreamAuthError("bureau", body.get("message", "credit report request failed"))
        return body["data"]
