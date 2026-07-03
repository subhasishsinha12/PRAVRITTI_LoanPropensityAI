# sandbox-aa

Mock Sahamati / ReBIT Account Aggregator gateway. Implements the consent
artefact lifecycle and FI request/fetch flow closely enough to demo real AA
mechanics — real ECDH/JWS crypto is a placeholder (`keyMaterial`,
`signedArtefact` are not cryptographically valid); production adds session
key exchange and encrypted FI payloads over the AA's push/pull APIs.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/Consent` | FIU submits consent request → `consentHandle`, status PENDING |
| POST | `/Consent/{handle}/approve` | Demo-convenience: simulates customer approval in the AA app → ACTIVE |
| GET | `/Consent/{id}` | Fetch artefact + status (by handle or consent_id) |
| POST | `/FI/request` | Requires ACTIVE consent → `session_id` |
| GET | `/FI/fetch/{session_id}` | Returns ReBIT-style Deposit FI data |
| POST | `/Consent/{id}/revoke` | REVOKED; subsequent FI requests 403 with `ERR_CONSENT_INACTIVE` |

## Env vars

- `AA_DB_PATH` (default `/app/data/sandbox_aa.db`)
- `CUSTOMER_DATA_PATH` (default `/data/artifacts/customers.csv`)

## Tests

`pytest services/sandbox-aa/tests` covers PENDING → ACTIVE → FI-fetch →
REVOKED → 403.

## What production replaces here

The real Sahamati AA network: FIU/FIP registration with the Central Registry,
ECDH key exchange + JWS-signed consent artefacts, and encrypted FI data
exchange over the AA's notification callbacks.
