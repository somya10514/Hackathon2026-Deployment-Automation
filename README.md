# C6 Deployment Automation

A hackathon prototype for requesting, reviewing, simulating, validating, and auditing software deployments across **DEV → QA → UAT → PROD**. It demonstrates how a deployment control tower can reduce repetitive release coordination while keeping people in control of risky decisions.

> **Important:** This repository is a local demo, not a production deployment system. Deployments and rollbacks are simulated on the local machine. The GitHub Actions adapter only logs the request it *would* send; it does not call GitHub or deploy to cloud infrastructure.

## Why this project exists

Moving releases between environments can involve repeated manual checks, approvals, coordination, and post-deployment verification. This prototype puts those steps into one visible workflow so a team can:

- See which version of each component is in each environment.
- Check a request for readiness before it reaches an approver.
- Review a risk summary and require human approval before deployment.
- Run simulated deployment and component-specific health checks.
- Propose a rollback if validation fails, with a human approval gate.
- Keep an event history and generate a Word closure report.

## How it works

The main workflow is:

1. **Request** — choose a component, version, source, and target environment; provide change, dependency, and test information.
2. **Readiness** — check that the component/version exists, the environment promotion is valid, required configuration and dependencies are acceptable, and upstream tests are ready.
3. **Risk and approval** — produce a risk summary and deployment plan. A person approves or rejects the request. A deployment cannot start without approval.
4. **Deploy** — run the selected adapter. The local adapter copies simulated version files; the GitHub Actions adapter records a dry-run dispatch request and then simulates locally.
5. **Validate** — run checks for the component type. Successful deployments close; failed checks can propose rollback.
6. **Rollback and close** — a person must approve a proposed rollback. The workflow records events and writes a DOCX report when it closes.

The supported promotion order is `build → dev → qa → uat → prod`. A new build enters DEV; later promotions move one environment at a time.

### AI behavior

The application can use an optional Amethyst-compatible LLM endpoint to create summaries and risk/rollback advice. Without valid LLM settings—or if the service is unavailable—the demo uses deterministic rule-based fallbacks and remains usable. See [`.env.example`](.env.example). Never commit real credentials.

## Architecture

| Part | Technology | Responsibility |
|---|---|---|
| Dashboard | React, Vite | Pipeline view, new deployment form, approvals, and deployment history/details |
| API | FastAPI, Pydantic, Uvicorn | Serves the dashboard API and runs workflow operations |
| Workflow | Python modules in `backend/` | Readiness, approval, deployment, validation, rollback, reporting, and event history |
| Component definitions | JSON in `apps/` | Component type, owner, deploy adapter, and readiness policy |
| Demo release content | `components/<component>/versions/` | Simulated version files and configuration |
| Local environment state | `environments/` | Simulated deployed versions for DEV, QA, UAT, and PROD |
| Persistence/output | `data/`, `reports/` | SQLite deployment/event store and generated DOCX reports |

The Vite development server proxies dashboard `/api` requests to the FastAPI server at `http://127.0.0.1:8000`.

### Example components

The repository includes three invented sample components, each with versions `v1.0`, `v1.1`, and `v1.2`:

- `orders-api` — simulated Cloud Run-style service; checks health, version, and stability.
- `sales-daily-dag` — simulated Airflow DAG; checks DAG structure and dependencies.
- `sales-marts-dbt` — simulated dbt project; checks models, tests, and references.

The `v1.2` examples intentionally contain failures to demonstrate validation and rollback.

## Prerequisites

- Python 3.10 or newer
- Node.js 20.19+ or 22.12+ and npm (Node.js 26 also works; these versions satisfy the Vite engine requirement)
- Git, if you are cloning the repository

On Windows, Node.js can be installed from the official Node.js installer or managed with [fnm](https://github.com/Schniz/fnm). If PowerShell cannot find `fnm`, open a new terminal or refresh PATH; then initialize fnm for that session with:

```powershell
fnm env --use-on-cd --shell powershell | Out-String | Invoke-Expression
```

## Setup

Run these commands from the repository root. The examples below use PowerShell on Windows; equivalent macOS/Linux activation is included.

### 1. Create and activate the Python environment

**Windows PowerShell:**

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

If PowerShell blocks activation, either allow scripts for the current user according to your organization's policy, or skip activation and run the environment's Python directly, for example:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

**macOS/Linux:**

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 2. Install dashboard dependencies

```powershell
cd frontend
npm ci
cd ..
```

Use `npm install` instead of `npm ci` if you intentionally changed dependencies and need to update the lockfile.

## Run the application

Start the backend and frontend in **two separate terminals**, both opened at the repository root. Activate `.venv` in the backend terminal.

**Terminal 1 — FastAPI backend:**

```powershell
python -m uvicorn api:app --app-dir backend --port 8000 --reload
```

The API documentation is available at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

**Terminal 2 — React dashboard:**

```powershell
cd frontend
npm run dev
```

Open [http://localhost:5173](http://localhost:5173). Leave both processes running while using the dashboard.

On macOS/Linux, the same backend command works after activating the virtual environment. The frontend commands are the same in any shell.

## Try the demo

1. Open the dashboard and click **Reset demo**. This clears existing demo requests and restores each component's validated `v1.0` in DEV.
2. Open **New deployment**, select a component and `v1.1`, and request a deployment to DEV.
3. Go to **Approvals** and approve it. The dashboard starts deployment only after approval and shows validation progress.
4. Promote `v1.1` from DEV to QA to see the next environment promotion.
5. Try `v1.2` in DEV. Its intentional validation failure demonstrates the rollback proposal and the separate rollback-approval step.
6. Open **History** to inspect the audit trail and download the generated Word report.

For all scripted scenarios—including not-ready requests, rejected approvals, exception review, mandatory approval, and rollback—run from the repository root with the Python environment active:

```powershell
python backend/demo.py
```

Additional test guidance is in [`docs/test-scenarios.md`](docs/test-scenarios.md).

## API overview

The dashboard uses these FastAPI routes (all prefixed with `/api`):

| Method | Route | Purpose |
|---|---|---|
| `GET` | `/pipeline`, `/apps` | List environment state and registered components |
| `GET` | `/deployments`, `/deployments/{id}` | List deployment requests or inspect one with its events |
| `POST` | `/deployments` | Submit a request and run readiness checks |
| `POST` | `/deployments/{id}/approve` or `/reject` | Record an approval decision |
| `POST` | `/deployments/{id}/run` | Start an approved deployment in a background task |
| `POST` | `/deployments/{id}/review-exceptions` | Review readiness exceptions |
| `POST` | `/deployments/{id}/approve-rollback` | Approve a proposed rollback |
| `GET` | `/deployments/{id}/report` | Download the closure report |
| `POST` | `/demo/reset` | Reset local demo state |

Use the interactive API docs at `/docs` for request/response schemas.

## Project layout

```text
.
├── apps/                  # One JSON manifest per deployable component
├── api/                   # Unused Express scaffold; the running API is the FastAPI app below
├── backend/               # FastAPI app and workflow modules
├── components/            # Simulated component versions and config
├── data/                  # SQLite deployment database (created/updated at runtime)
├── docs/                  # Runbook, API contract, scenarios, component onboarding
├── environments/          # Simulated DEV, QA, UAT, and PROD state
├── frontend/              # React dashboard and Vite configuration
├── reports/               # Generated DOCX closure reports
├── .env.example           # Optional LLM configuration template
└── requirements.txt       # Python dependencies
```

## Contributing / where to look

- To understand the API contract and state transitions, read [`docs/contract.md`](docs/contract.md).
- To add a deployable component, follow [`docs/onboarding-a-component.md`](docs/onboarding-a-component.md).
- To change readiness, risk, or workflow behavior, start in `backend/readiness.py`, `backend/llm.py`, or `backend/orchestrator.py`.
- To change deployment adapters or simulated deployments, see `backend/adapters.py`, `backend/deploy.py`, and `backend/rollback.py`.
- To change post-deployment checks or generated reports, see `backend/validation.py` and `backend/report.py`.
- To change dashboard screens, start in `frontend/src/App.jsx` and `frontend/src/components/`.

Keep the approval gate and environment promotion rules intact unless the team explicitly agrees to change the contract. The project is a prototype: do not connect it to real deployment credentials or production infrastructure without a separate security review and implementation plan.
