# agent-core

The Observe -> Reason -> Decide -> Act -> Learn loop, run per customer per
cycle as an explicit, inspectable state machine. Never calls sandbox URLs
directly — only feature-store, model-service, nba-engine, outreach and
governance, plus a thin CBS adapter for display names.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/agent/run/{customer_id}` | Run one full cycle |
| POST | `/agent/run-batch` | Body `{"customer_ids": [...]}` |
| POST | `/agent/feedback` | LEARN: ingest outcome events (clicked/applied/approved/disbursed) |
| GET | `/agent/learning-summary` | Per-channel sent/responded/applied + rates |
| GET | `/agent/activity?customer_id=` | Recent cycles (trace + decision) |

## Cycle mechanics

- **Observe**: fetch `FeatureVector`, detect AA gaps and behavioural triggers.
- **Reason**: `ReasoningProvider.reason(context)` — see `reasoning.py`. Default
  is `TemplateReasoner` (deterministic rules, no external calls); an
  `AnthropicReasoner` stub exists behind `REASONING_PROVIDER=anthropic` +
  `ANTHROPIC_API_KEY`.
- **Decide**: delegates to nba-engine.
- **Act**: dispatches via outreach / requests AA consent / enqueues HITL.
  High-value (offer > Rs 10L) or mid-band fraud (0.15-0.30) decisions are
  routed to HITL before any outreach is sent.
- Every cycle writes a `DecisionAuditRecord` to governance (snapshot hash,
  model versions, full trace, decision, actor).

## Env vars

- `FEATURE_STORE_URL`, `MODEL_SERVICE_URL`, `NBA_ENGINE_URL`, `OUTREACH_URL`, `GOVERNANCE_URL`
- `CBS_BASE_URL`, `CBS_CLIENT_ID`, `CBS_CLIENT_SECRET`
- `REASONING_PROVIDER` (`template` default | `anthropic`), `ANTHROPIC_API_KEY`

## What production replaces here

A real scheduler/orchestrator (e.g. Airflow/Temporal) driving cycles at
scale, with the same Observe/Reason/Decide/Act/Learn contract; the reasoning
layer could swap in a fine-tuned or larger LLM behind the same
`ReasoningProvider` interface.
