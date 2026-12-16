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

import manifests
import orchestrator as o
import store
from adapters import get_adapter
from config import ENV_ORDER
from deploy import get_state, reset_environments, set_validated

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


@app.get("/api/pipeline")
def pipeline():
    """One row per component, one cell per environment."""
    return [{"app": name, "component_type": m["component_type"], "description": m.get("description", ""),
             "envs": [{"env": e, **get_state(e, name)} for e in ENV_ORDER]}
            for name, m in manifests.load_all().items()]


@app.get("/api/apps")
def apps():
    out = []
    for name, m in manifests.load_all().items():
        out.append({
            "name": name, "component_type": m["component_type"], "description": m.get("description", ""),
            "owner": m.get("owner"), "adapter": m.get("deploy", {}).get("adapter"),
            "workflow": m.get("deploy", {}).get("workflow"),
            "versions": [{"version": v,
                          "dependencies": manifests.version_config(name, v).get("dependencies", [])}
                         for v in manifests.versions_for(name)],
        })
    return out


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
    """Clear everything and put v1.0 (validated) of every component into DEV."""
    store.init_db(reset=True)
    reset_environments()
    for name, m in manifests.load_all().items():
        get_adapter(m).deploy(m, "dev", "v1.0", [])
        set_validated("dev", name, True)
    return {"ok": True}
