"""Post-deployment smoke and stability checks (Tester owns this file).

Starts the app that is deployed in an environment, checks it, then stops it.
"""
import json
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request

from config import ENV_DIR
from deploy import get_state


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


def smoke_test(env, stability_calls=5):
    expected = get_state(env)["current_version"]
    app = ENV_DIR / env / "current" / "app.py"
    if not app.exists():
        return {"passed": False, "checks": [{"name": "app present", "passed": False,
                                             "detail": "nothing deployed"}]}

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
        checks.append({"name": "health", "passed": code == 200, "detail": f"HTTP {code}"})

        code, body = _get(base + "/version")
        got = body.get("version")
        checks.append({"name": "version", "passed": got == expected,
                       "detail": f"expected {expected}, got {got}"})

        ok = sum(1 for _ in range(stability_calls) if _get(base + "/health")[0] == 200)
        checks.append({"name": "stability", "passed": ok == stability_calls,
                       "detail": f"{ok}/{stability_calls} health calls ok"})
    finally:
        proc.terminate()
        proc.wait(timeout=5)

    return {"passed": all(c["passed"] for c in checks), "checks": checks}
