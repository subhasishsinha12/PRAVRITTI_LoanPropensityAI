import os
import tempfile

import pandas as pd
import pytest

TMP_DIR = tempfile.mkdtemp(prefix="pravritti-aa-test-")
os.environ["AA_DB_PATH"] = os.path.join(TMP_DIR, "test_sandbox_aa.db")
CUSTOMER_CSV = os.path.join(TMP_DIR, "customers.csv")
pd.DataFrame([{
    "customer_id": "CUST-000001", "name": "Ananya Desai", "city": "Surat",
    "avg_monthly_balance": 70000.0, "monthly_credits_avg": 62000.0, "monthly_debits_avg": 35000.0,
}]).to_csv(CUSTOMER_CSV, index=False)
os.environ["CUSTOMER_DATA_PATH"] = CUSTOMER_CSV


@pytest.fixture()
def client():
    from fastapi.testclient import TestClient

    from app.main import app

    return TestClient(app)
