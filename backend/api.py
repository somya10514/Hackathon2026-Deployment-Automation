"""REST API over the deployment workflow, used by the React dashboard.

Run from the project root:
  .\\.venv\\Scripts\\python.exe -m uvicorn api:app --app-dir backend --port 8000
Interactive docs: http://127.0.0.1:8000/docs
"""
from pathlib import Path
from typing import Dict, List, Optional

from fastapi import BackgroundTasks, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

import orchestrator as o
import store
from config import ENV_ORDER, VERSIONS_DIR
from deploy import deploy, get_state, reset_environments, set_validated

app = FastAPI(title="C6 Deployment Automation API")
app.add_middleware(CORSMiddleware, allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
                   allow_methods=["*"], allow_headers=["*"])

store.init_db()


class NewDeployment(BaseModel):
    app: str = "sample-app"
    version: str
    from_env: str
    to_env: str
    config_changes: List[str] = Field(default_factory=list)
    dependencies: List[str] = Field(default_factory=list)
    test_results: Dict[str, str] = Field(default_factory=dict)


class Decision(BaseModel):
    approver: str = "approver"
    comment: str = ""


def _get_or_404(dep_id):
    dep = store.get(dep_id)
    if not dep:
        raise HTTPException(404, f"Deployment {dep_id} not found")
    return dep


def _detail(dep_id):
    dep = _get_or_404(dep_id)
    dep["events"] = store.get_events(dep_id)
    return dep


def _workflow(fn, *args):
    try:
        fn(*args)
    except o.WorkflowError as e:
        raise HTTPException(409, str(e))
    except Exception as e:
        raise HTTPException(500, f"{type(e).__name__}: {e}")


@app.get("/api/environments")
def environments():
    return [{"env": e, **get_state(e)} for e in ENV_ORDER]


@app.get("/api/versions")
def versions():
    return sorted(p.name for p in VERSIONS_DIR.iterdir() if p.is_dir())


@app.get("/api/deployments")
def deployments():
    return store.list_all()


@app.get("/api/deployments/{dep_id}")
def deployment(dep_id: int):
    return _detail(dep_id)


@app.post("/api/deployments")
def submit(body: NewDeployment):
    dep_id = o.submit(**body.model_dump())
    return _detail(dep_id)


@app.post("/api/deployments/{dep_id}/approve")
def approve(dep_id: int, body: Decision):
    _workflow(o.approve, dep_id, body.approver, body.comment)
    return _detail(dep_id)


@app.post("/api/deployments/{dep_id}/reject")
def reject(dep_id: int, body: Decision):
    _workflow(o.reject, dep_id, body.approver, body.comment)
    return _detail(dep_id)


@app.post("/api/deployments/{dep_id}/run")
def run(dep_id: int, background: BackgroundTasks):
    """Starts the deployment and returns at once; the dashboard polls for progress."""
    _workflow(o.begin_deployment, dep_id)  # enforces the approval gate
    background.add_task(o.execute_deployment, dep_id)
    return _detail(dep_id)


class ExceptionReview(BaseModel):
    reviewer: str = "reviewer"
    decision: str  # "override" or "reject"
    reason: str = ""


@app.post("/api/deployments/{dep_id}/review-exceptions")
def review_exceptions(dep_id: int, body: ExceptionReview):
    _workflow(o.review_exceptions, dep_id, body.reviewer, body.decision, body.reason)
    return _detail(dep_id)


@app.post("/api/deployments/{dep_id}/approve-rollback")
def approve_rollback(dep_id: int, body: Decision):
    _workflow(o.approve_rollback, dep_id, body.approver, body.comment)
    return _detail(dep_id)


@app.get("/api/deployments/{dep_id}/report")
def report(dep_id: int):
    dep = _get_or_404(dep_id)
    if not dep["report_path"] or not Path(dep["report_path"]).exists():
        raise HTTPException(404, "Report not available yet")
    return FileResponse(dep["report_path"], filename=f"deployment_{dep_id}.docx")


@app.post("/api/demo/reset")
def demo_reset():
    """Clear everything and put v1.0 (validated) into DEV as the starting point."""
    store.init_db(reset=True)
    reset_environments()
    deploy("dev", "v1.0")
    set_validated("dev", True)
    return {"ok": True}
