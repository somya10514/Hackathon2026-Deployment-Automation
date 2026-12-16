# C6 Deployment Request Contract

This is the agreement every module follows. **Do not change it without telling the team.**

## Environments
Order: `dev -> qa -> uat -> prod`.
A brand-new build enters at `dev` (use `from_env = "build"`).
Every other deployment is a promotion from the previous environment.

## Deployment request

| Field | Type | Meaning |
|---|---|---|
| `id` | integer | Assigned by the store |
| `app` | text | Application name (a component registered in `apps/`, e.g. `orders-api`) |
| `version` | text | e.g. `v1.1` (must exist in `components/<app>/versions/`) |
| `from_env` | text | `build`, `dev`, `qa`, `uat` |
| `to_env` | text | `dev`, `qa`, `uat`, `prod` |
| `config_changes` | list of text | Human-readable config changes in this release |
| `dependencies` | list of text | Libraries the release needs |
| `test_results` | object | Upstream test results, e.g. `{"unit": "passed"}` |
| `status` | text | See status flow below |
| `risk_level` | text | `LOW`, `MEDIUM`, `HIGH` (set by the AI) |
| `risk_summary` | text | Plain-language risk assessment |
| `approver` | text | Who approved or rejected |
| `approval_comment` | text | Optional comment |
| `report_path` | text | Closure report file |
| `created_at` / `updated_at` | timestamp | Set by the store |

## Status flow

```
REQUESTED
  -> NOT_READY                       (readiness failed; human reviews exceptions)
  -> AWAITING_APPROVAL               (readiness OK, AI risk summary written)
        -> REJECTED -> CLOSED
        -> APPROVED -> DEPLOYING -> VALIDATING
              -> SUCCESS -> CLOSED
              -> FAILED / ROLLBACK_PROPOSED
                    -> (human approves) ROLLED_BACK -> CLOSED
```

**Rule:** a deployment can only reach `DEPLOYING` from `APPROVED`. No exceptions.

## Smoke test result shape
```json
{"passed": false, "checks": [{"name": "health", "passed": false, "detail": "HTTP 500"}]}
```

## Who owns what
| Area | Owner | Files |
|---|---|---|
| Orchestrator, AI, readiness | Python dev | `backend/orchestrator.py`, `llm.py`, `readiness.py` |
| Sample app, deploy, rollback | Talend dev | `components/`, `apps/`, `backend/deploy.py`, `backend/rollback.py`, `backend/adapters.py` |
| Smoke and stability checks, scenarios | Tester | `backend/validation.py`, `docs/test-scenarios.md` |
| Store and history | DBA | `backend/store.py`, `data/` |

