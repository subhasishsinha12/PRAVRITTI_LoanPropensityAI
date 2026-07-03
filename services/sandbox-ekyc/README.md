# sandbox-ekyc

Mock eKYC / CKYC service. `POST /ckyc/search` and `POST /verify` return
deterministic success for seeded customers; pass `?simulate=fail` to inject a
failure for testing the LOS gateway's error-handling path.

## Env vars

- `CUSTOMER_DATA_PATH` (default `/data/artifacts/customers.csv`)

## What production replaces here

CKYCR / UIDAI Aadhaar-based eKYC integrations (XML/OTP flows), typically via
a licensed KYC User Agency (KUA).
