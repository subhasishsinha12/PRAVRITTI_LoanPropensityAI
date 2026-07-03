"""Waits for every sandbox/service to report healthy, then pushes the
training-run model registry (ml/artifacts/registry.json) into governance.
Run after `docker compose up` (or after starting services locally).
"""
import json
import os
import sys
import time

import httpx

SERVICES = {
    "sandbox-cbs": "http://localhost:8001",
    "sandbox-aa": "http://localhost:8002",
    "sandbox-bureau": "http://localhost:8003",
    "sandbox-ekyc": "http://localhost:8004",
    "feature-store": "http://localhost:8010",
    "model-service": "http://localhost:8020",
    "nba-engine": "http://localhost:8031",
    "outreach": "http://localhost:8040",
    "los-gateway": "http://localhost:8041",
    "governance": "http://localhost:8060",
    "agent-core": "http://localhost:8030",
}

REGISTRY_PATH = os.path.join(os.path.dirname(__file__), "..", "ml", "artifacts", "registry.json")


def wait_healthy(name: str, base_url: str, retries: int = 30, delay: float = 2.0) -> bool:
    for attempt in range(retries):
        try:
            resp = httpx.get(f"{base_url}/health", timeout=3)
            if resp.status_code == 200:
                print(f"  [OK] {name}")
                return True
        except httpx.RequestError:
            pass
        time.sleep(delay)
    print(f"  [FAIL] {name} did not become healthy")
    return False


def main():
    print("Waiting for all services to become healthy...")
    all_ok = True
    for name, url in SERVICES.items():
        all_ok &= wait_healthy(name, url)
    if not all_ok:
        print("Some services failed health checks — check `docker compose logs`.")
        sys.exit(1)

    if not os.path.exists(REGISTRY_PATH):
        print(f"No registry.json at {REGISTRY_PATH} — run `make train` first.")
        sys.exit(1)

    with open(REGISTRY_PATH) as f:
        registry = json.load(f)
    resp = httpx.post(f"{SERVICES['governance']}/registry/bulk", json=registry, timeout=10)
    print("Model registry seeded into governance:", resp.json())
    print("\nAll services healthy. Ready for `make demo` or the dashboard at http://localhost:5173")


if __name__ == "__main__":
    main()
