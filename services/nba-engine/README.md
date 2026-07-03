# nba-engine

Deterministic next-best-action policy. `POST /decide` ranks products by
`EV = propensity x approval_probability x est_margin(product, amount)`,
applies policy guards, and returns the top action plus 2 runners-up.

## Guards

- Fraud score > 0.30 -> `ROUTE_TO_REVIEW`
- AA data gap + meaningful propensity -> `REQUEST_AA_CONSENT`
- Outreach cool-off (< 14 days since last contact) -> `NO_ACTION`
- FOIR > 55% -> `ROUTE_TO_REVIEW`
- Bureau score >= 700 -> committed pre-approved offer; else a soft/explore message
- Best channel `RM_CALL` -> `NOTIFY_RM` instead of `SEND_OUTREACH`

Product economics (monthly rate, tenor, margin rate) are illustrative
constants documented in `app/main.py::PRODUCT_PARAMS` — not calibrated
pricing.

## Env vars

None — pure function of its request body (no external calls).

## What production replaces here

A calibrated pricing/margin engine and possibly a contextual-bandit or
RL-based policy layered on top of these deterministic guards; the
explainable rule/EV core would remain as a safety floor.
