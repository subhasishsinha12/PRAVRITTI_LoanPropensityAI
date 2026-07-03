# governance

Model registry, append-only decision audit log, drift monitor, fairness
checks, HITL console, and the DPDP data-access log.

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| POST | `/registry/bulk` | Bulk-upsert from `ml/train.py` |
| GET | `/registry` | Models, versions, metrics, data hash, champion/challenger status |
| POST | `/audit` | Append a `DecisionAuditRecord` |
| GET | `/audit?customer_id=` | Filterable audit list |
| GET | `/audit/{audit_id}` | Full record for replay |
| POST | `/data-access` | Log a data pull (DPDP) |
| GET | `/data-access?customer_id=` | DPDP data-access log |
| POST | `/hitl/enqueue` | Push a decision to the HITL queue |
| GET | `/hitl/queue?status=PENDING` | List queue items |
| POST | `/hitl/{id}/approve\|modify\|reject` | Resolve (comment mandatory); writes back into the linked audit record |
| POST | `/drift/run` | Body `{"inject_shift": bool}`; PSI per top-10 feature + score PSI; GREEN/AMBER/RED |
| GET | `/drift/latest` | Latest drift run |
| POST | `/fairness/run` | Approval-rate/offer-rate parity by gender and age band |
| GET | `/fairness/latest` | Latest fairness run |

## Env vars

- `GOVERNANCE_DB_PATH`
- `CUSTOMER_DATA_PATH` (baseline population for drift/fairness)

## What production replaces here

A real MLOps governance stack (MLflow registry, Evidently/whylogs drift
monitoring, a proper case-management HITL tool, and a DPDP/GDPR-grade
consent + access ledger) — this service collapses those into one FastAPI
app + SQLite for the prototype.
