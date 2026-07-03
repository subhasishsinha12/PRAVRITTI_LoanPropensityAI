# PRAVRITTI (प्रवृत्ति)

An agentic Loan Propensity AI platform that sits above a bank's Loan
Origination System (LOS): a unified Customer 360, five model families, an
Observe → Reason → Decide → Act → Learn agent loop, SHAP-explained scores,
and a governance layer with audit, drift, fairness, and human-in-the-loop
review — all running on synthetic data behind swappable adapter contracts.

This is a hackathon-grade, architecture-honest prototype. It does **not**
connect to any real bank, handle real PII, or include production
auth/SSO/Kubernetes/Kafka — see [Path to Production](#path-to-production).

## Architecture

```mermaid
flowchart TB
    subgraph Sandboxes["Sandbox integrations (disposable)"]
        CBS["sandbox-cbs<br/>IDBI-style API banking"]
        AA["sandbox-aa<br/>Sahamati/ReBIT AA gateway"]
        Bureau["sandbox-bureau"]
        EKYC["sandbox-ekyc"]
    end

    subgraph Core["Core platform"]
        FS["feature-store<br/>registry + materialisation + consent"]
        MS["model-service<br/>5 model families + SHAP"]
        Agent["agent-core<br/>Observe-Reason-Decide-Act-Learn"]
        NBA["nba-engine<br/>EV-ranked policy"]
        Outreach["outreach<br/>channel simulator"]
        LOS["los-gateway<br/>EKYC->RULES->PRICING->DOCS->APPROVED->DISBURSED"]
        Gov["governance<br/>registry, audit, drift, fairness, HITL"]
    end

    Dash["dashboard<br/>React command deck"]

    FS -->|CBSAdapter| CBS
    FS -->|AAAdapter| AA
    FS -->|BureauAdapter| Bureau
    LOS -->|EKYCAdapter| EKYC
    LOS -->|BureauAdapter| Bureau
    Outreach -->|RM notify| CBS

    Agent --> FS
    Agent --> MS
    Agent --> NBA
    Agent --> Outreach
    Agent --> Gov
    MS --> FS
    FS --> Gov

    Dash --> CBS
    Dash --> FS
    Dash --> MS
    Dash --> Agent
    Dash --> Outreach
    Dash --> LOS
    Dash --> Gov
```

**Adapter rule**: `agent-core` and `feature-store` never call sandbox URLs
directly. They call adapter classes (`adapters.py` in each service)
implementing the `CBSAdapter` / `AAAdapter` / `BureauAdapter` / `EKYCAdapter`
protocols defined in `shared/contracts/pravritti_contracts/adapters.py`.
Concrete sandbox implementations read base URLs + credentials from env vars.
A production adapter is a new class with the same shape and new env vars —
zero changes anywhere else.

## Monorepo layout

```
pravritti/
├── docker-compose.yml, Makefile, .env.example
├── shared/contracts/          # pravritti_contracts — shared Pydantic schemas
├── services/
│   ├── sandbox-cbs/           # mock IDBI-style API banking portal
│   ├── sandbox-aa/            # mock Sahamati/ReBIT AA gateway
│   ├── sandbox-bureau/        # mock credit bureau
│   ├── sandbox-ekyc/          # mock eKYC/CKYC
│   ├── feature-store/         # feature registry + serving + consent
│   ├── model-service/         # training-artifact serving + SHAP
│   ├── agent-core/            # Observe-Reason-Decide-Act-Learn loop
│   ├── nba-engine/            # next-best-action policy
│   ├── outreach/              # channel simulator
│   ├── los-gateway/           # mock LOS decision flow
│   └── governance/            # audit, registry, drift, fairness, HITL
├── ml/
│   ├── synth/generate.py      # synthetic Indian retail-lending panel
│   ├── train.py                # trains all 5 model families
│   └── artifacts/              # models + SHAP explainers (gitignored)
├── dashboard/                  # React 18 + Vite command deck
└── scripts/{seed,demo}.py
```

Every service has its own README with endpoints, env vars, and a "what
production replaces here" note.

## Quickstart

```bash
# 1. Generate synthetic data + train all models (writes ml/artifacts/)
make train

# 2. Boot the full stack (11 services + dashboard)
make up

# 3. Wait for health checks, seed the model registry into governance
make seed

# 4. Open the dashboard
open http://localhost:5173

# 5. Run the scripted judge demo against the live stack
make demo            # narrated, pauses between beats
python scripts/demo.py --headless   # or straight through, exits 0 on success
```

`make train` is deterministic (seed=54) — two fresh runs produce identical
`ml/artifacts/customers.csv` (verified by hash) and the hero customer's
scores are stable across runs.

## Demo walkthrough (scripts/demo.py)

1. **Seed + batch-score** a portfolio sample — Command Centre fills up.
2. **Meet Ananya Desai** (Surat, salaried, `CUST-000001`) — high PL
   propensity, driven by loan-page browsing, EMI-calculator use, and salary
   regularity (shown as signed SHAP reason codes).
3. **No AA consent yet** → the agent's first decision is
   `REQUEST_AA_CONSENT`. Approve in the sandbox AA app → bank-statement
   features light up.
4. **Agent decides** a pre-approved WhatsApp Personal Loan offer at 7:30pm,
   with two EV-ranked runners-up shown for "why this and not that."
5. **Simulate a click** → application → LOS journey (EKYC → RULES → PRICING
   → DOCS → APPROVED → DISBURSED).
6. **Governance beat**: full audit trail for Ananya, a fairness check, an
   injected-drift run (forces AMBER), and a human-in-the-loop override on a
   high-ticket second customer.
7. **Revoke Ananya's consent** — watch her bank-statement features die live.
8. **Learning Loop** — outreach → response → apply funnel updates in
   real time.

## Path to Production

| Layer | Prototype | Production swap |
|---|---|---|
| Core banking | `sandbox-cbs` (mock IDBI-style API banking) | Real bank API-Banking gateway; new `CBSAdapter` implementation, same interface |
| Account Aggregator | `sandbox-aa` (consent lifecycle, no real crypto) | Real Sahamati AA network integration with ECDH/JWS; new `AAAdapter` |
| Bureau / eKYC | Mock sandboxes | Licensed bureau (CIBIL/Experian/CRIF) and CKYC/UIDAI integrations |
| Feature store | SQLite + on-demand materialisation | Feast/Tecton-style online+offline split, streaming materialisation |
| Model serving | In-process joblib + SHAP | MLflow/Seldon/BentoML with champion/challenger rollout |
| Reasoning | `TemplateReasoner` (deterministic rules) | Swap in `AnthropicReasoner` (or a fine-tuned model) behind the same `ReasoningProvider` protocol |
| Orchestration | docker-compose, on-demand agent cycles | Airflow/Temporal-scheduled cycles at portfolio scale |
| Governance | Single FastAPI + SQLite | MLflow registry + Evidently/whylogs drift + a real HITL case-management tool + DPDP/GDPR-grade consent ledger |
| Auth | None (sandbox demo) | OAuth2/OIDC SSO, per-service mTLS, secrets manager |

## Quality bar

- Type hints throughout; Pydantic contracts shared via `pravritti-contracts`, never redefined per service.
- Adapters raise typed errors (`ConsentInactiveError`, `UpstreamAuthError`, `UpstreamUnavailableError`) that the agent handles as decisions, not crashes.
- Deterministic demo: fixed seeds end-to-end (`ml/synth/generate.py` seed=54).
- `pytest services/sandbox-aa/tests` covers the full consent lifecycle: PENDING → ACTIVE → FI-fetch → REVOKED → 403.
