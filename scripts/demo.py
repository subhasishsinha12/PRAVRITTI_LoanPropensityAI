"""Scripted 5-minute judge walkthrough for PRAVRITTI.

Run against a live stack (`make up` then `make seed`), either interactively
(pauses on Enter between beats) or headless for CI/verification:

    python scripts/demo.py            # narrated, pauses on Enter
    python scripts/demo.py --headless # runs straight through, exits 0 on success
"""
import argparse
import sys
import time

import httpx

CBS = "http://localhost:8001"
AA = "http://localhost:8002"
FEATURE_STORE = "http://localhost:8010"
MODEL_SERVICE = "http://localhost:8020"
AGENT_CORE = "http://localhost:8030"
OUTREACH = "http://localhost:8040"
LOS_GATEWAY = "http://localhost:8041"
GOVERNANCE = "http://localhost:8060"

HERO = "CUST-000001"
SECOND_CUSTOMER = "CUST-000002"

HEADLESS = False


def narrate(title: str, body: str = ""):
    print(f"\n{'=' * 72}\n{title}\n{'=' * 72}")
    if body:
        print(body)
    if not HEADLESS:
        input("\n[Enter to continue] ")


def call(method: str, url: str, **kwargs) -> dict:
    resp = httpx.request(method, url, timeout=20, **kwargs)
    body = resp.json()
    if body.get("status") not in (None, "SUCCESS"):
        raise RuntimeError(f"{method} {url} -> {body}")
    return body.get("data", body)


def step1_seed_and_score():
    narrate("Step 1 — Seed & batch-score the portfolio", "Scoring a sample of customers so the Command Centre fills up.")
    dir_ = call("GET", f"{CBS}/api/v1/customers", params={"limit": 20})
    ids = [c["customerId"] for c in dir_["customers"]]
    batch = call("POST", f"{MODEL_SERVICE}/score/batch", json=ids)
    print(f"Scored {batch['count']} customers. Sample:")
    for cid, s in list(batch["scores"].items())[:3]:
        print(f"  {cid}: PL propensity={s['propensity_pl']:.2f}, approval={s['approval_probability']:.2f}")


def step2_hero_customer():
    narrate(
        "Step 2 — Meet the hero customer",
        "Ananya Desai, Surat, salaried. Long tenure, regular salary credits, low utilisation.",
    )
    score = call("POST", f"{MODEL_SERVICE}/score/{HERO}")
    print(f"Ananya's PL propensity: {score['propensity_pl']:.2f} | approval: {score['approval_probability']:.2f}")
    print("Top reason codes:")
    for c in score["reason_codes"]["propensity_pl"][:3]:
        print(f"  {c['human_label']}: {c['impact_pct']:+.1f}% ({c['direction']})")


def step3_consent_flow():
    narrate(
        "Step 3 — Agent observes the AA gap",
        "No active AA consent yet — the agent's first move should be REQUEST_AA_CONSENT.",
    )
    # Ensure a clean slate: revoke if somehow already active from a prior run.
    consent = call("GET", f"{FEATURE_STORE}/consent/{HERO}")
    if consent.get("status") == "ACTIVE":
        call("POST", f"{FEATURE_STORE}/consent/revoke/{HERO}")

    cycle = call("POST", f"{AGENT_CORE}/agent/run/{HERO}")
    action = cycle["decision"]["action_type"]
    print(f"Agent decision: {action}")
    assert action == "REQUEST_AA_CONSENT", f"expected REQUEST_AA_CONSENT, got {action}"

    narrate("Step 3b — Approve consent in the sandbox AA app", "Simulating the customer tapping 'Approve' in their AA app.")
    approved = call("POST", f"{FEATURE_STORE}/consent/approve/{HERO}")
    print(f"Consent status: {approved['status']}")
    assert approved["status"] == "ACTIVE"

    features = call("GET", f"{FEATURE_STORE}/features/{HERO}")
    gaps = [f for f in features["freshness"] if not f["is_available"]]
    print(f"Remaining feature gaps after consent: {len(gaps)} (expect 0)")


def step4_outreach_decision():
    narrate("Step 4 — Agent decides the next-best-action", "With full features available, the agent should now send an outreach offer.")
    cycle = call("POST", f"{AGENT_CORE}/agent/run/{HERO}")
    decision = cycle["decision"]
    print(f"Action: {decision['action_type']} via {decision.get('channel')}")
    print(f"Message: {decision.get('message_text')}")
    if decision.get("offer"):
        print(f"Offer: Rs {decision['offer']['amount']:,.0f} @ {decision['offer']['tenor_months']}m")
    print("Runners-up:")
    for r in decision.get("runners_up", []):
        print(f"  {r['product']} — EV {r['expected_value']}")
    return decision


def step5_los_journey(decision: dict):
    narrate("Step 5 — Simulate a click and drive the LOS journey to disbursal")
    events = call("GET", f"{OUTREACH}/feed", params={"customer_id": HERO, "limit": 1})
    if events["events"]:
        event_id = events["events"][0]["event_id"]
        call("POST", f"{OUTREACH}/simulate-response/{event_id}", json={"response": "APPLIED"})
        print(f"Simulated response on outreach event {event_id}")

    offer = decision.get("offer") or {"amount": 500000, "tenor_months": 48}
    app = call("POST", f"{LOS_GATEWAY}/application", json={
        "customer_id": HERO, "product": decision.get("product", "PL"),
        "requested_amount": offer["amount"], "tenor_months": offer["tenor_months"],
    })
    app_id = app["application_id"]
    for _ in range(6):
        app = call("POST", f"{LOS_GATEWAY}/application/{app_id}/advance")
        print(f"  LOS stage -> {app['stage']} ({app['status']})")
        if app["status"] in ("DISBURSED", "REJECTED"):
            break
        time.sleep(0.3)
    assert app["status"] == "DISBURSED", f"expected DISBURSED, got {app['status']}"
    return app


def step6_governance_beat():
    narrate("Step 6 — Governance: audit trail, fairness, drift, HITL override")
    audit = call("GET", f"{GOVERNANCE}/audit", params={"customer_id": HERO})
    print(f"Audit records for {HERO}: {len(audit['records'])}")

    fairness = call("POST", f"{GOVERNANCE}/fairness/run")
    print(f"Fairness check: flagged groups = "
          f"{fairness['results']['gender']['flagged_groups'] + fairness['results']['age_band']['flagged_groups']}")

    drift = call("POST", f"{GOVERNANCE}/drift/run", json={"inject_shift": True})
    print(f"Drift check (injected): status = {drift['status']}")

    narrate("Step 6b — HITL override on a high-ticket second customer")
    audit_id = None
    audit_body = call("POST", f"{GOVERNANCE}/audit", json={
        "customer_id": SECOND_CUSTOMER, "cycle_id": "demo-hitl", "snapshot_hash": "demo",
        "model_versions": {}, "scores": {}, "reasoning_trace": ["High-ticket offer requires RM sign-off"],
        "decision": {"action_type": "ROUTE_TO_REVIEW", "offer": {"amount": 1500000}}, "actor": "agent",
    })
    audit_id = audit_body["audit_id"]
    hitl = call("POST", f"{GOVERNANCE}/hitl/enqueue", json={
        "audit_id": audit_id, "customer_id": SECOND_CUSTOMER,
        "reason": "Offer Rs 15,00,000 exceeds Rs 10,00,000 HITL threshold", "payload": {"amount": 1500000},
    })
    resolved = call("POST", f"{GOVERNANCE}/hitl/{hitl['hitl_id']}/approve", json={
        "actor": "RM-Priya", "comment": "Reviewed income documents; approved for RM-assisted disbursal.",
    })
    print(f"HITL resolved: {resolved['status']} by {resolved['actor']}")


def step7_revoke_consent():
    narrate("Step 7 — Revoke consent live", "Watch bank-statement features die the moment consent is revoked.")
    call("POST", f"{FEATURE_STORE}/consent/revoke/{HERO}")
    features = call("GET", f"{FEATURE_STORE}/features/{HERO}")
    gaps = [f["feature_name"] for f in features["freshness"] if not f["is_available"]]
    print(f"Feature gaps after revoke: {len(gaps)} (expect >0) -> {gaps[:3]}...")
    assert len(gaps) > 0


def step8_learning_loop():
    narrate("Step 8 — Learning Loop", "Outreach -> response -> apply funnel so far.")
    summary = call("GET", f"{AGENT_CORE}/agent/learning-summary")
    for row in summary["channels"]:
        print(f"  {row['channel']}: sent={row['sent']} responded={row['responded']} applied={row['applied']}")
    print("\nDemo complete — see the dashboard at http://localhost:5173 for the full picture.")


def main():
    global HEADLESS
    parser = argparse.ArgumentParser()
    parser.add_argument("--headless", action="store_true", help="run without pausing, exit 0 on success")
    args = parser.parse_args()
    HEADLESS = args.headless

    try:
        step1_seed_and_score()
        step2_hero_customer()
        step3_consent_flow()
        decision = step4_outreach_decision()
        step5_los_journey(decision)
        step6_governance_beat()
        step7_revoke_consent()
        step8_learning_loop()
    except Exception as e:
        print(f"\nDEMO FAILED: {e}", file=sys.stderr)
        sys.exit(1)

    print("\nAll steps completed successfully.")
    sys.exit(0)


if __name__ == "__main__":
    main()
