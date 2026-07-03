# outreach

Simulates outreach channels (WhatsApp/SMS/Email/RM-call/Push). Stores every
`OutreachEvent`; `GET /feed` powers the dashboard's activity feed;
`POST /simulate-response/{event_id}` lets the demo fake a customer clicking,
which also forwards the outcome to agent-core's `/agent/feedback` LEARN step.
RM-channel sends post a 3-bullet talking-points brief to sandbox-cbs's RM
notification intake.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/send` | Dispatch an outreach event |
| GET | `/feed?customer_id=` | Recent events |
| GET | `/last-sent/{customer_id}` | Most recent event (used for cool-off checks) |
| POST | `/simulate-response/{event_id}` | Fake a response; forwards outcome to agent-core |

## Env vars

- `OUTREACH_DB_PATH`, `CBS_BASE_URL`, `CBS_CLIENT_ID`, `CBS_CLIENT_SECRET`, `AGENT_CORE_URL`

## What production replaces here

Real channel integrations (WhatsApp Business API, SMS/Email gateways, RM CRM
task queues) behind the same `/send` contract.
