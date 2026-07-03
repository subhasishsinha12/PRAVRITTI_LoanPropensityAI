def test_full_consent_lifecycle(client):
    resp = client.post("/Consent", json={"customer_id": "CUST-000001", "customer_vua": "ananya@mock-aa"})
    assert resp.status_code == 200
    body = resp.json()["data"]
    handle = body["consentHandle"]
    assert body["status"] == "PENDING"

    resp = client.get(f"/Consent/{handle}")
    assert resp.json()["data"]["status"] == "PENDING"

    resp = client.post(f"/Consent/{handle}/approve")
    assert resp.status_code == 200
    artefact = resp.json()["data"]
    assert artefact["status"] == "ACTIVE"
    consent_id = artefact["consentId"]
    assert consent_id

    resp = client.post("/FI/request", json={"customer_id": "CUST-000001", "consent_id": consent_id})
    assert resp.status_code == 200
    session_id = resp.json()["data"]["sessionId"]

    resp = client.get(f"/FI/fetch/{session_id}")
    assert resp.status_code == 200
    fi_data = resp.json()["data"]["fiData"]
    assert "Account" in fi_data
    assert fi_data["Account"]["Transactions"]["Transaction"]

    resp = client.post(f"/Consent/{consent_id}/revoke")
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "REVOKED"

    resp = client.get(f"/Consent/{consent_id}")
    assert resp.json()["data"]["status"] == "REVOKED"

    resp = client.post("/FI/request", json={"customer_id": "CUST-000001", "consent_id": consent_id})
    assert resp.status_code == 403
    assert resp.json()["errorCode"] == "ERR_CONSENT_INACTIVE"

    resp2 = client.post("/Consent", json={"customer_id": "CUST-000001", "customer_vua": "ananya@mock-aa"})
    handle2 = resp2.json()["data"]["consentHandle"]
    client.post(f"/Consent/{handle2}/approve")
    fi_req = client.post("/FI/request", json={"customer_id": "CUST-000001", "consent_id": handle2})
    session2 = fi_req.json()["data"]["sessionId"]
    fetch2 = client.get(f"/FI/fetch/{session2}")
    assert fetch2.status_code == 200
