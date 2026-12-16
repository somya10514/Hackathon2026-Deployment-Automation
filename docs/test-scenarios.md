# Demo and Test Scenarios (keep it to these 6)

Run them all automatically with:
```
python backend/demo.py
```

| # | Scenario | Steps | Expected result |
|---|---|---|---|
| 1 | Not ready | Request v1.1 -> `prod` while it is not in `uat` | Status `NOT_READY` with a list of reasons. Nothing deployed. |
| 1b | Exception review | New deployment with upstream tests = `failed`, then in Approvals type a reason and click Override | Readiness Agent flags the exception, human overrides with a reason, risk is raised to MEDIUM, approval is requested. Blocking problems (scenario 1) cannot be overridden. |
| 2 | Rejected | Request v1.1 -> `dev`, approver clicks Reject | Status `REJECTED` then `CLOSED`. Nothing deployed. |
| 3 | Happy path | v1.1 -> `dev`, approve, then promote to `qa` | `SUCCESS`, smoke test passes, report written. |
| 4 | Failure and rollback (once per component type) | v1.2 (broken) -> `dev`, approve, for `orders-api`, `sales-daily-dag` and `sales-marts-dbt` | Type-specific checks fail (health 500 / DAG syntax error / missing dbt model), `ROLLBACK_PROPOSED`, approver approves rollback, `ROLLED_BACK`, component is healthy on v1.1 again. The deploy log shows the dry-run GitHub Actions call. |
| 5 | Approval is mandatory | Try to run a deployment that is not `APPROVED` | Blocked with an error. |
| 6 | Audit trail | Open a finished deployment | Every status change, with time and approver, is recorded. |

## Smoke checklist (after each deploy)
- [ ] `/health` returns 200
- [ ] `/version` matches the version requested
- [ ] 5 repeated `/health` calls all succeed (stability)
