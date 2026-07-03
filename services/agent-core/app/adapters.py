import os
import time

import httpx


class CBSAdapterImpl:
    """Minimal CBS client — agent-core only needs the customer's display name
    for personalising messages; feature-store owns the full CBS relationship.
    """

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
                data={"grant_type": "client_credentials", "client_id": self.client_id, "client_secret": self.client_secret},
                timeout=5,
            )
        body = resp.json()
        self._token = body["data"]["access_token"]
        self._token_exp = time.time() + body["data"]["expires_in"]
        return self._token

    async def get_customer(self, customer_id: str) -> dict:
        token = await self._get_token()
        async with httpx.AsyncClient() as client:
            resp = await client.get(
                f"{self.base_url}/api/v1/customers/{customer_id}",
                headers={"Authorization": f"Bearer {token}"}, timeout=5,
            )
        body = resp.json()
        if body.get("status") != "SUCCESS":
            raise ValueError(body.get("message", "customer lookup failed"))
        return body["data"]
