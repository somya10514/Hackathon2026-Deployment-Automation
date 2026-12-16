# Onboarding a new component

A component is one deployable thing (an Airflow DAG, a Cloud Run service, a dbt project...).
Nothing in the workflow, approvals, AI or dashboard changes. You only add:

1. **A manifest**: `apps/<name>.json`
   ```json
   {
     "name": "orders-api",
     "component_type": "cloudrun-service",
     "owner": "sales-platform-team",
     "deploy": {"adapter": "github_actions_dry_run", "repo": "org/repo", "ref": "main",
                "workflow": "cd-cloudrun-deploy.yml", "inputs": {"service": "orders-api"}},
     "readiness": {"required_config_keys": ["app", "dependencies"],
                   "approved_dependencies": ["flask", "requests"]}
   }
   ```
2. **Versions** (simulated source for the demo): `components/<name>/versions/<version>/` with `VERSION` and `config.json`.
3. **A deploy adapter** if the tool is new: add a class in `backend/adapters.py` (`plan`, `deploy`, `rollback`) and register it in `ADAPTERS`.
4. **Post-deployment checks** for a new component type: add a function in `backend/validation.py` and register it in `CHECKERS`.

## Built-in adapters
| Adapter | What it does |
|---|---|
| `local_simulation` | Copies versions between the `environments/` folders (demo). |
| `github_actions_dry_run` | Builds the GitHub Actions `workflow_dispatch` call that would trigger the real pipeline, logs it, **does not send it**, then simulates the result locally. |

## Built-in component types and their checks
| Type | Post-deployment checks |
|---|---|
| `cloudrun-service` | `/health`, `/version`, stability (5 calls) |
| `airflow-dag` | DAG file compiles, `dag_id`, schedule, tasks, dependencies |
| `dbt-models` | models present, every model has tests, every `ref()` resolves |

All components in this repo are **invented examples** modelled on a typical GCP data platform.
