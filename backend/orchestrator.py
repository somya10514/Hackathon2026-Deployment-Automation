"""The 5-stage deployment workflow (Python dev owns this file).

1 Readiness -> 2 Approval -> 3 Deploy -> 4 Validate -> 5 Close (or roll back)
Each stage is handled by a named agent. A human must approve before deploy, may review
readiness exceptions, and must approve any rollback.
"""
import llm
import manifests
import store
from adapters import get_adapter
from deploy import get_state, set_validated
from readiness import readiness_check
from report import write_report
from validation import smoke_test

READINESS = "Readiness Agent"
APPROVAL = "Approval Agent"
DEPLOYER = "Deployment Agent"
VALIDATOR = "Validation Agent"
CLOSER = "Closure Agent"


class WorkflowError(Exception):
    pass


def _require(dep, *allowed):
    if dep["status"] not in allowed:
        raise WorkflowError(f"Deployment {dep['id']} is {dep['status']}; "
                            f"this step needs {' or '.join(allowed)}")


# ---- Stage 1: readiness ----
def submit(app, version, from_env, to_env, config_changes=None,
           dependencies=None, test_results=None):
    component_type = manifests.get(app)["component_type"] if manifests.exists(app) else None
    dep_id = store.create_request(app, version, from_env, to_env, config_changes,
                                  dependencies, test_results, component_type)
    dep = store.get(dep_id)

    result = readiness_check(dep)
    summary = llm.readiness_summary(dep, result)
    store.update(dep_id, readiness=result)

    if not result["ready"]:
        store.set_status(dep_id, "NOT_READY", summary, READINESS, detail={"checks": result["checks"]})
        return dep_id

    store.set_status(dep_id, "READY", summary, READINESS, detail={"checks": result["checks"]})
    _request_approval(dep_id)
    return dep_id


def review_exceptions(dep_id, reviewer, decision, reason):
    """A human decides what to do with failed readiness checks."""
    dep = store.get(dep_id)
    _require(dep, "NOT_READY")
    if decision not in ("override", "reject"):
        raise WorkflowError("Decision must be 'override' or 'reject'")
    if not (reason or "").strip():
        raise WorkflowError("A reason is required when reviewing exceptions")
    readiness = dep["readiness"] or {}

    if decision == "reject":
        store.set_status(dep_id, "REJECTED", f"Exceptions reviewed and rejected: {reason}",
                         reviewer, approver=reviewer, approval_comment=reason)
        close(dep_id)
        return
    if not readiness.get("can_override"):
        raise WorkflowError("This deployment has blocking issues and cannot be overridden")

    failed = [c["name"] for c in readiness["checks"] if not c["passed"]]
    store.set_status(dep_id, "READY", f"Exceptions reviewed and overridden by {reviewer}: {reason}",
                     reviewer, detail={"overridden": failed, "reason": reason})
    _request_approval(dep_id, overrides=failed)


# ---- Stage 2: approval request ----
def _request_approval(dep_id, overrides=None):
    dep = store.get(dep_id)
    history = [d for d in store.list_all() if d["app"] == dep["app"] and d["id"] != dep_id]
    risk = llm.assess_risk(dep, history, overrides)
    current = get_state(dep["to_env"], dep["app"])["current_version"]
    plan = get_adapter(manifests.get(dep["app"])).plan(manifests.get(dep["app"]), dep["to_env"],
                                                       dep["version"])
    summary = llm.approval_summary(dep, risk, current, overrides, plan)
    store.set_status(dep_id, "AWAITING_APPROVAL",
                     f"Approval requested. {risk['risk_level']} risk.", APPROVAL,
                     detail={"summary": summary},
                     risk_level=risk["risk_level"], risk_summary=risk["summary"],
                     deployment_summary=summary)


def approve(dep_id, approver, comment=""):
    _require(store.get(dep_id), "AWAITING_APPROVAL")
    store.set_status(dep_id, "APPROVED", f"Approved. {comment}".strip(), approver,
                     approver=approver, approval_comment=comment)


def reject(dep_id, approver, comment=""):
    _require(store.get(dep_id), "AWAITING_APPROVAL")
    store.set_status(dep_id, "REJECTED", f"Rejected. {comment}".strip(), approver,
                     approver=approver, approval_comment=comment)
    close(dep_id)


# ---- Stage 3 + 4: deploy and validate ----
def begin_deployment(dep_id):
    """The mandatory approval gate. Marks the deployment as started."""
    dep = store.get(dep_id)
    _require(dep, "APPROVED")
    store.set_status(dep_id, "DEPLOYING", f"Deploying {dep['version']} to {dep['to_env'].upper()}",
                     DEPLOYER)


def execute_deployment(dep_id):
    """Runs after begin_deployment (can run in the background)."""
    dep = store.get(dep_id)
    try:
        log = []
        manifest = manifests.get(dep["app"])
        get_adapter(manifest).deploy(manifest, dep["to_env"], dep["version"], log)
        store.add_event(dep_id, "DEPLOYING", "Deployment steps completed", DEPLOYER, {"log": log})

        store.set_status(dep_id, "VALIDATING", "Running post-deployment checks", VALIDATOR)
        result = smoke_test(dep["to_env"], dep["app"])
        store.update(dep_id, validation=result)
        summary = llm.validation_summary(dep, result)

        if result["passed"]:
            set_validated(dep["to_env"], dep["app"], True)
            store.set_status(dep_id, "SUCCESS", summary, VALIDATOR, detail={"checks": result["checks"]})
            close(dep_id)
        else:
            store.set_status(dep_id, "FAILED", summary, VALIDATOR, detail={"checks": result["checks"]})
            advice = llm.recommend_rollback(dep, result)
            store.set_status(dep_id, "ROLLBACK_PROPOSED", advice["reason"], CLOSER)
    except Exception as e:  # make sure a crash is visible instead of leaving it "DEPLOYING"
        store.set_status(dep_id, "FAILED", f"Deployment crashed: {type(e).__name__}: {e}", DEPLOYER)
        close(dep_id)


def run_deployment(dep_id):
    begin_deployment(dep_id)
    execute_deployment(dep_id)
    return store.get(dep_id)["validation"]


# ---- Stage 5: closure and rollback ----
def approve_rollback(dep_id, approver, comment=""):
    dep = store.get(dep_id)
    _require(dep, "ROLLBACK_PROPOSED")
    manifest = manifests.get(dep["app"])
    log = []
    get_adapter(manifest).rollback(manifest, dep["to_env"], log)
    result = smoke_test(dep["to_env"], dep["app"])
    store.update(dep_id, validation=result)
    if result["passed"]:
        set_validated(dep["to_env"], dep["app"], True)
    store.set_status(dep_id, "ROLLED_BACK",
                     f"Rollback approved by {approver}. {comment}".strip(), approver,
                     detail={"log": log})
    store.add_event(dep_id, "ROLLED_BACK", llm.validation_summary(dep, result), VALIDATOR,
                    {"checks": result["checks"]})
    close(dep_id)


def close(dep_id):
    dep = store.get(dep_id)
    summary = llm.closure_summary(dep, store.get_events(dep_id))
    path = write_report(dep, store.get_events(dep_id), summary)
    store.set_status(dep_id, "CLOSED", summary, CLOSER, detail={"report": path.name},
                     report_path=str(path))
