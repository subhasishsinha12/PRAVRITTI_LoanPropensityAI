# sandbox-cbs

Mock IDBI-style API-Banking portal: OAuth2 client-credentials + REST account
services. Endpoint shapes are representative of Indian bank developer
portals; IDBI-specific specs are not public. The `CBSAdapter` protocol
(`shared/contracts/pravritti_contracts/adapters.py`) is the stable surface —
this sandbox is disposable.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/oauth2/token` | client_credentials grant, returns bearer token |
| GET | `/api/v1/customers/{customer_id}` | KYC-lite profile |
| GET | `/api/v1/accounts/{customer_id}` | accounts + balances |
| GET | `/api/v1/accounts/{customer_id}/transactions?months=6` | statement lines |
| POST | `/api/v1/notifications/rm` | RM notification intake (used by outreach) |

All routes except `/oauth2/token` and `/health` require `Authorization: Bearer <token>`.
Response envelope: `{"status":"SUCCESS","data":{...},"requestId":...,"timestamp":...}`;
errors use `{"status":"FAILURE","errorCode":"ERR_...", ...}`.

## Env vars

- `CUSTOMER_DATA_PATH` (default `/data/artifacts/customers.csv`)
- `CBS_CLIENT_ID`, `CBS_CLIENT_SECRET`

## What production replaces here

A real bank's API-Banking gateway (OAuth2 authorization server, live core
banking accounts/transactions, RM CRM integration). Only the `CBSAdapter`
implementation changes — callers are unaffected.
