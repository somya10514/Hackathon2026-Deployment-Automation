"""Runs all demo scenarios automatically. Usage: python backend/demo.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import manifests  # noqa: E402
import orchestrator as o  # noqa: E402
import store  # noqa: E402
from adapters import get_adapter  # noqa: E402
from deploy import get_state, reset_environments, set_validated  # noqa: E402

API = "orders-api"
DEPS = {"orders-api": ["flask", "requests"],
        "sales-daily-dag": ["apache-airflow-providers-google", "pandas"],
        "sales-marts-dbt": ["dbt-bigquery"]}


def baseline():
    """v1.0 of every component, validated, running in DEV."""
    store.init_db(reset=True)
    reset_environments()
    for name in manifests.load_all():
        m = manifests.get(name)
        get_adapter(m).deploy(m, "dev", "v1.0", [])
        set_validated("dev", name, True)


def show(dep_id):
    dep = store.get(dep_id)
    print(f"  -> #{dep_id} {dep['app']} {dep['version']} status={dep['status']} risk={dep['risk_level']}")
    return dep


def step(text):
    print(f"\n=== {text}")


def submit(app, version, from_env, to_env, changes=(), tests=None):
    return o.submit(app, version, from_env, to_env, list(changes), DEPS[app], tests or {"unit": "passed"})


def main():
    baseline()

    step("Scenario 1: NOT READY (orders-api v1.1 -> prod, but it is not in uat)")
    d = submit(API, "v1.1", "uat", "prod")
    dep = show(d)
    print("     reasons:", store.get_events(d)[-1]["message"])
    assert dep["status"] == "NOT_READY"
    try:
        o.review_exceptions(d, "boss", "override", "just ship it")
        raise SystemExit("ERROR: a blocking issue was overridden!")
    except o.WorkflowError as e:
        print("     cannot override:", e)

    step("Scenario 1b: EXCEPTION REVIEW (upstream tests failed, human overrides with a reason)")
    d = submit(API, "v1.1", "build", "dev", ["log_level INFO->DEBUG"], {"unit": "failed"})
    dep = show(d)
    assert dep["status"] == "NOT_READY" and dep["readiness"]["can_override"]
    o.review_exceptions(d, "boss", "override", "Re-ran the tests manually, they passed")
    dep = show(d)
    assert dep["status"] == "AWAITING_APPROVAL" and dep["risk_level"] != "LOW"
    o.reject(d, "boss", "Changed my mind")

    step("Scenario 2: REJECTED (orders-api v1.1 -> dev)")
    d = submit(API, "v1.1", "build", "dev", ["log_level INFO->DEBUG"])
    show(d)
    o.reject(d, "boss", "Not now")
    assert store.get(d)["status"] == "CLOSED" and get_state("dev", API)["current_version"] == "v1.0"
    print("     dev still runs", get_state("dev", API)["current_version"])

    step("Scenario 5: approval is mandatory")
    d = submit(API, "v1.1", "build", "dev", ["log_level INFO->DEBUG"])
    try:
        o.run_deployment(d)
        raise SystemExit("ERROR: deployment ran without approval!")
    except o.WorkflowError as e:
        print("  blocked:", e)

    step("Scenario 3: HAPPY PATH (orders-api v1.1 -> dev -> qa)")
    print("  ", store.get(d)["deployment_summary"].replace("\n", "\n   "))
    o.approve(d, "boss", "Looks good")
    o.run_deployment(d)
    dep = show(d)
    assert dep["status"] == "CLOSED" and dep["validation"]["passed"]
    d2 = submit(API, "v1.1", "dev", "qa")
    o.approve(d2, "boss")
    o.run_deployment(d2)
    show(d2)
    print("     qa runs", get_state("qa", API)["current_version"])

    step("Scenario 4: FAILURE then ROLLBACK, once per component type")
    for app in manifests.load_all():
        m = manifests.get(app)
        print(f"\n  [{m['component_type']}] {app}")
        if app != API:  # bring DEV to v1.1 first (orders-api is already there)
            good = submit(app, "v1.1", "build", "dev", ["config updated"])
            o.approve(good, "boss")
            o.run_deployment(good)
        bad = submit(app, "v1.2", "build", "dev", ["breaking change"])
        o.approve(bad, "boss", "Go")
        o.run_deployment(bad)
        dep = show(bad)
        assert dep["status"] == "ROLLBACK_PROPOSED", dep["status"]
        failed = [c for c in dep["validation"]["checks"] if not c["passed"]]
        print("     failed checks:", "; ".join(f"{c['name']} ({c['detail']})" for c in failed))
        o.approve_rollback(bad, "boss")
        dep = show(bad)
        assert get_state("dev", app)["current_version"] == "v1.1"
        print("     dev is back on", get_state("dev", app)["current_version"])
    last = bad

    step("Scenario 6: audit trail and deploy log for the last failed deployment")
    for e in store.get_events(last):
        print(f"  {e['ts']}  {e['status']:<18} {e['actor']:<17} {e['message']}")
        for line in (e.get("detail") or {}).get("log", []):
            print(f"{'':>63}- {line}")

    print("\nAll scenarios passed. Reports are in the 'reports' folder.")


if __name__ == "__main__":
    main()
