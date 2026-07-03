# feature-store

Feature registry + online feature serving + the AA consent relationship.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| GET | `/registry` | Feature registry (from `features.yaml`) |
| POST | `/consent/request/{customer_id}` | Requests AA consent (PENDING) |
| POST | `/consent/approve/{customer_id}` | Demo-convenience approval → ACTIVE |
| POST | `/consent/revoke/{customer_id}` | Revokes consent |
| GET | `/consent/{customer_id}` | Cached consent status |
| POST | `/materialize/{customer_id}` | Pulls CBS + Bureau + (if ACTIVE) AA, computes derived features, logs data access |
| GET | `/features/{customer_id}` | Materializes fresh and returns `FeatureVector` + freshness |

AA-sourced features (`monthly_credits_avg`, `bounce_count_6m`, `foir`, ...)
refuse to materialize without an ACTIVE consent — the gap is returned
explicitly via `freshness[].gap_reason` so the agent can decide to request
consent rather than silently degrade.

## Env vars

- `CBS_BASE_URL`, `CBS_CLIENT_ID`, `CBS_CLIENT_SECRET`
- `AA_BASE_URL`
- `BUREAU_BASE_URL`, `BUREAU_TOKEN`
- `GOVERNANCE_URL`
- `FEATURE_STORE_DB_PATH`

## What production replaces here

Adapters point at real CBS/Bureau/AA endpoints; materialization would run on
a schedule/stream (not on-demand) with a proper online/offline feature-store
split (e.g. Feast + Redis) instead of a single SQLite row cache.
