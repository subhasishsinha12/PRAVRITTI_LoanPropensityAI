import os

import httpx


class EKYCAdapterImpl:
    def __init__(self):
        self.base_url = os.environ.get("EKYC_BASE_URL", "http://sandbox-ekyc:8000")

    async def verify(self, customer_id: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(f"{self.base_url}/verify", json={"customer_id": customer_id}, timeout=5)
        return resp.json()


class BureauAdapterImpl:
    def __init__(self):
        self.base_url = os.environ.get("BUREAU_BASE_URL", "http://sandbox-bureau:8000")
        self.token = os.environ.get("BUREAU_TOKEN", "pravritti-bureau-demo-token")

    async def get_credit_report(self, customer_id: str) -> dict:
        async with httpx.AsyncClient() as client:
            resp = await client.post(
                f"{self.base_url}/credit-report", json={"customer_id": customer_id},
                headers={"Authorization": f"Bearer {self.token}"}, timeout=5,
            )
        return resp.json()
