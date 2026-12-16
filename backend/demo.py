"""Runs all demo scenarios automatically. Usage: python backend/demo.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import orchestrator as o  # noqa: E402
import store  # noqa: E402
from deploy import deploy, get_state, reset_environments, set_validated  # noqa: E402

APP = "sample-app"


def show(title, dep_id):
    dep = store.get(dep_id)
    print(f"  -> #{dep_id} status={dep['status']} risk={dep['risk_level']}")
    return dep


def step(text):
    print(f"\n=== {text}")


def main():
    store.init_db(reset=True)
    reset_environments()

    # Baseline: v1.0 already running in DEV
    deploy("dev", "v1.0")
    set_validated("dev", True)

    step("Scenario 1: NOT READY (v1.1 -> prod, but it is not in uat)")
    d = o.submit(APP, "v1.1", "uat", "prod")
    dep = show("", d)
    print("     reasons:", store.get_events(d)[-1]["message"])
    assert dep["status"] == "NOT_READY"
    try:
        o.review_exceptions(d, "boss", "override", "just ship it")
        raise SystemExit("ERROR: a blocking issue was overridden!")
    except o.WorkflowError as e:
        print("     cannot override:", e)

    step("Scenario 1b: EXCEPTION REVIEW (v1.0 -> qa not validated, human overrides)")
    deploy("dev", "v1.1")  # running in dev but NOT validated yet
    d = o.submit(APP, "v1.1", "dev", "qa", [], ["flask", "requests"], {"unit": "passed"})
    dep = show("", d)
    assert dep["status"] == "NOT_READY" and dep["readiness"]["can_override"]
    o.review_exceptions(d, "boss", "override", "Validated manually by QA team")
    dep = show("", d)
    assert dep["status"] == "AWAITING_APPROVAL" and dep["risk_level"] != "LOW"
    o.reject(d, "boss", "Changed my mind")
    deploy("dev", "v1.0")  # restore the baseline for the next scenarios
    set_validated("dev", True)

    step("Scenario 2: REJECTED (v1.1 -> dev)")
    d = o.submit(APP, "v1.1", "build", "dev", ["log_level INFO->DEBUG"], ["flask", "requests"],
                 {"unit": "passed"})
    show("", d)
    o.reject(d, "boss", "Not now")
    assert store.get(d)["status"] == "CLOSED" and get_state("dev")["current_version"] == "v1.0"
    print("     dev still runs", get_state("dev")["current_version"])

    step("Scenario 5: approval is mandatory")
    d = o.submit(APP, "v1.1", "build", "dev", ["log_level INFO->DEBUG"], ["flask", "requests"],
                 {"unit": "passed"})
    try:
        o.run_deployment(d)
        raise SystemExit("ERROR: deployment ran without approval!")
    except o.WorkflowError as e:
        print("  blocked:", e)

    step("Scenario 3: HAPPY PATH (v1.1 -> dev -> qa)")
    print("  ", store.get(d)["risk_summary"])
    o.approve(d, "boss", "Looks good")
    result = o.run_deployment(d)
    show("", d)
    assert store.get(d)["status"] == "CLOSED" and result["passed"]
    d2 = o.submit(APP, "v1.1", "dev", "qa", [], ["flask", "requests"], {"unit": "passed"})
    o.approve(d2, "boss")
    o.run_deployment(d2)
    show("", d2)
    print("     qa runs", get_state("qa")["current_version"])

    step("Scenario 4: FAILURE then ROLLBACK (broken v1.2 -> dev)")
    d3 = o.submit(APP, "v1.2", "build", "dev", ["db_pool_size added"],
                  ["flask", "requests", "pydantic"], {"unit": "passed"})
    print("  ", store.get(d3)["risk_summary"])
    o.approve(d3, "boss", "Go")
    o.run_deployment(d3)
    dep = show("", d3)
    print("   AI says:", store.get_events(d3)[-1]["message"])
    assert dep["status"] == "ROLLBACK_PROPOSED"
    o.approve_rollback(d3, "boss")
    dep = show("", d3)
    assert get_state("dev")["current_version"] == "v1.1"
    print("     dev is back on", get_state("dev")["current_version"])

    step("Scenario 6: audit trail for the failed deployment")
    for e in store.get_events(d3):
        print(f"  {e['ts']}  {e['status']:<18} {e['actor']:<7} {e['message']}")

    print("\nAll scenarios passed. Reports are in the 'reports' folder.")


if __name__ == "__main__":
    main()
