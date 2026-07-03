# sandbox-bureau

Mock credit bureau. `POST /credit-report` returns score, enquiries,
tradelines, utilisation and DPD history for a `customer_id`, bearer-auth
protected.

## Env vars

- `CUSTOMER_DATA_PATH` (default `/data/artifacts/customers.csv`)
- `BUREAU_TOKEN` (default `pravritti-bureau-demo-token`)

## What production replaces here

A real bureau integration (CIBIL/Experian/CRIF/Equifax) via their B2B API,
typically mTLS + API-key auth and PDF/XML report parsing.
