"""The 5-stage deployment workflow (Python dev owns this file).

1 Readiness -> 2 Approval -> 3 Deploy -> 4 Validate -> 5 Close (or roll back)
A human must approve before deploy, and again before any rollback.
"""
import store
from deploy import deploy, set_validated
from llm import assess_risk, recommend_rollback
from readiness import readiness_check
from report import write_report
from rollback import rollback
from validation import smoke_test


class WorkflowError(Exception):
    pass


def _require(dep, *allowed):
    if dep["status"] not in allowed:
        raise WorkflowError(f"Deployment {dep['id']} is {dep['status']}; "
                            f"this step needs {' or '.join(allowed)}")


# ---- Stage 1 + 2: readiness and approval request ----
def submit(app, version, from_env, to_env, config_changes=None,
           dependencies=None, test_results=None):
    dep_id = store.create_request(app, version, from_env, to_env,
                                  config_changes, dependencies, test_results)
    dep = store.get(dep_id)

    result = readiness_check(dep)
    if not result["ready"]:
        store.set_status(dep_id, "NOT_READY", "; ".join(result["exceptions"]))
        return dep_id

    history = [d for d in store.list_all() if d["app"] == app and d["id"] != dep_id]
    risk = assess_risk(dep, history)
    store.set_status(dep_id, "AWAITING_APPROVAL",
                     f"Approval requested. {risk['summary']}",
                     risk_level=risk["risk_level"], risk_summary=risk["summary"])
    return dep_id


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
def run_deployment(dep_id):
    dep = store.get(dep_id)
    _require(dep, "APPROVED")  # the mandatory approval gate

    store.set_status(dep_id, "DEPLOYING", f"Deploying {dep['version']} to {dep['to_env']}")
    deploy(dep["to_env"], dep["version"])

    store.set_status(dep_id, "VALIDATING", "Running smoke and stability checks")
    result = smoke_test(dep["to_env"])

    if result["passed"]:
        set_validated(dep["to_env"], True)
        store.set_status(dep_id, "SUCCESS", "All post-deployment checks passed")
        close(dep_id, result)
    else:
        advice = recommend_rollback(dep, result)
        store.set_status(dep_id, "FAILED", "Post-deployment checks failed")
        store.set_status(dep_id, "ROLLBACK_PROPOSED", advice["reason"])
    return result


# ---- Stage 5: closure and rollback ----
def approve_rollback(dep_id, approver, comment=""):
    dep = store.get(dep_id)
    _require(dep, "ROLLBACK_PROPOSED")
    rollback(dep["to_env"])
    result = smoke_test(dep["to_env"])
    if result["passed"]:
        set_validated(dep["to_env"], True)
    store.set_status(dep_id, "ROLLED_BACK",
                     f"Rolled back by {approver}. Environment healthy after rollback: "
                     f"{result['passed']}", approver)
    close(dep_id, result)


def close(dep_id, validation=None):
    dep = store.get(dep_id)
    path = write_report(dep, store.get_events(dep_id), validation)
    store.set_status(dep_id, "CLOSED", f"Report written: {path.name}", report_path=str(path))
