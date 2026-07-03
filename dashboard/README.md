# dashboard

React 18 + Vite command deck. Talks directly to each microservice from the
browser (no BFF) — every FastAPI service enables permissive CORS for this
reason. No hardcoded data: every page fetches from the real services.

## Pages

1. **Command Centre** — portfolio KPIs, EV-ranked opportunity table, live agent activity feed, drift status.
2. **Customer 360** — search, score gauges, SHAP reason-code bars + "what can improve", feature freshness grid, reasoning trace timeline.
3. **Agent Decisions** — NBA queue with runners-up, filter by action type, full audit-record drill-down.
4. **Consent & Open Banking** — request/approve/revoke AA consent, watch bank-statement features light up or grey out live.
5. **Governance** — model registry, drift (with inject-drift demo button), fairness, HITL approve/modify/reject console, DPDP data-access log.
6. **Learning Loop** — outreach → response → apply funnel by channel.

## Dev

```
npm install
npm run dev
```

Configure service URLs in `.env` (see `.env` for defaults matching the
`docker-compose.yml` port mapping).

## Aesthetic

Dark navy (`#0D1B2A`) / panel (`#132238`) / gold (`#C9A227`) accents,
Cormorant Garamond headings, IBM Plex Mono for numbers/codes, Inter for body
text — configured in `tailwind.config.js` and `index.css`.
