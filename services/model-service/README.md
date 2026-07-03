# model-service

Serves the five trained model families (application propensity x4 products,
approval probability, fraud/EWS, affordability, CLV) plus channel
preference, with SHAP-based reason codes and "what can improve" guidance.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/score/{customer_id}` | `ScoreBundle` — all scores + reason codes |
| POST | `/score/batch` | Body: list of customer_ids |
| GET | `/models` | Passthrough of the governance model registry snapshot (`registry.json`) |

Missing features (e.g. AA-gated fields without ACTIVE consent) are imputed
with training-set medians/modes from `feature_defaults.json` so a score is
still produced — the agent layer, not the scorer, decides whether to request
consent for a fuller picture.

## Env vars

- `ML_ARTIFACTS_DIR` (default `/data/artifacts`)
- `FEATURE_STORE_URL`

## What production replaces here

A real model-serving layer (e.g. MLflow/Seldon/BentoML) with model registry
promotion (champion/challenger), canary scoring, and online feature
consistency checks — this service intentionally collapses those into one
process for the prototype.
