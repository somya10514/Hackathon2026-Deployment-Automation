"""Post-deployment checks, chosen by component type (Tester owns this file).

  cloudrun-service : starts the service, checks /health, /version and stability
  airflow-dag      : checks the DAG file compiles and has an id, schedule and tasks
  dbt-models       : checks models exist, have tests, and every ref() resolves

All return {"passed": bool, "checks": [{"name", "passed", "detail"}, ...]}.
"""
import json
import re
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

import manifests
from config import ENV_DIR
from deploy import get_state


def _check(name, passed, detail):
    return {"name": name, "passed": bool(passed), "detail": detail}


def _result(checks):
    return {"passed": all(c["passed"] for c in checks), "checks": checks}


# ---------------- cloud run service ----------------
def _free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _get(url):
    try:
        with urllib.request.urlopen(url, timeout=3) as r:
            return r.status, json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception as e:  # connection refused etc.
        return None, {"error": str(e)}


def _service_checks(current, expected, stability_calls=5):
    app = current / "app.py"
    if not app.exists():
        return [_check("Service present", False, "app.py not found")]
    port = _free_port()
    proc = subprocess.Popen([sys.executable, str(app), str(port)])
    base = f"http://127.0.0.1:{port}"
    checks = []
    try:
        for _ in range(30):  # wait up to ~3s for startup
            if _get(base + "/version")[0] == 200:
                break
            time.sleep(0.1)
        code, _ = _get(base + "/health")
        checks.append(_check("health", code == 200, f"HTTP {code}"))
        code, body = _get(base + "/version")
        checks.append(_check("version", body.get("version") == expected,
                             f"expected {expected}, got {body.get('version')}"))
        ok = sum(1 for _ in range(stability_calls) if _get(base + "/health")[0] == 200)
        checks.append(_check("stability", ok == stability_calls,
                             f"{ok}/{stability_calls} health calls ok"))
    finally:
        proc.terminate()
        proc.wait(timeout=5)
    return checks


# ---------------- airflow dag ----------------
def _dag_checks(current, expected):
    files = list(current.glob("*.py"))
    if not files:
        return [_check("DAG file present", False, "no .py file found")]
    source = files[0].read_text(encoding="utf-8")
    checks = []
    try:
        compile(source, files[0].name, "exec")
        checks.append(_check("DAG file compiles", True, files[0].name))
    except SyntaxError as e:
        checks.append(_check("DAG file compiles", False, f"SyntaxError line {e.lineno}: {e.msg}"))
    dag_id = re.search(r'dag_id\s*=\s*"([^"]+)"', source)
    checks.append(_check("dag_id defined", dag_id, dag_id.group(1) if dag_id else "missing"))
    checks.append(_check("schedule defined", re.search(r"schedule\s*=", source), "schedule=..."))
    tasks = len(re.findall(r"task_id\s*=", source))
    checks.append(_check("has tasks", tasks >= 2, f"{tasks} task(s)"))
    checks.append(_check("task dependencies set", ">>" in source, "uses >>"))
    return checks


# ---------------- dbt models ----------------
def _dbt_checks(current, expected):
    models_dir = current / "models"
    sql = {p.stem: p.read_text(encoding="utf-8") for p in models_dir.glob("*.sql")}
    schema = (models_dir / "schema.yml").read_text(encoding="utf-8") if (models_dir / "schema.yml").exists() else ""
    checks = [_check("SQL models present", len(sql) > 0, f"{len(sql)} model(s): {', '.join(sorted(sql))}")]
    untested = [m for m in sql if not re.search(rf"-\s*name:\s*{re.escape(m)}\b", schema)]
    checks.append(_check("Every model has tests", not untested,
                         "all models covered in schema.yml" if not untested
                         else f"no tests for: {', '.join(untested)}"))
    refs = {r for text in sql.values() for r in re.findall(r"ref\('([^']+)'\)", text)}
    missing = sorted(refs - set(sql))
    checks.append(_check("ref() targets exist", not missing,
                         "all ref() targets resolve" if not missing
                         else f"missing models: {', '.join(missing)}"))
    return checks


CHECKERS = {
    "cloudrun-service": _service_checks,
    "airflow-dag": _dag_checks,
    "dbt-models": _dbt_checks,
}


def smoke_test(env, app):
    manifest = manifests.get(app)
    expected = get_state(env, app)["current_version"]
    current = ENV_DIR / env / app / "current"
    if not current.exists():
        return _result([_check("Component present", False, "nothing deployed")])

    checker = CHECKERS.get(manifest["component_type"])
    if checker is None:
        return _result([_check("Validator", False, f"No checks for type {manifest['component_type']}")])

    deployed = (current / "VERSION").read_text().strip() if (current / "VERSION").exists() else None
    checks = checker(current, expected)
    if manifest["component_type"] != "cloudrun-service":  # the service already checks /version
        checks.insert(0, _check("version", deployed == expected, f"expected {expected}, got {deployed}"))
    return _result(checks)
