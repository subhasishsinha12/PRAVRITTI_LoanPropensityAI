# los-gateway

Mock Loan Origination System decision flow: `EKYC -> RULES -> PRICING ->
DOCS -> APPROVED -> DISBURSED`. Each `POST /application/{id}/advance` call
executes the current stage's logic and moves forward (or REJECTED).

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/application` | Create an application from an accepted offer |
| POST | `/application/{id}/advance` | Execute current stage, advance the state machine |
| GET | `/application/{id}` | Full journey timeline |
| GET | `/applications?customer_id=` | List applications |

## Env vars

- `LOS_DB_PATH`, `EKYC_BASE_URL`, `BUREAU_BASE_URL`, `BUREAU_TOKEN`

## What production replaces here

A real LOS/LMS (e.g. Finflux, Nucleus, or an in-house origination platform)
with underwriter workflows, document management, and disbursement rails —
this collapses the journey into one FastAPI state machine for the demo.
