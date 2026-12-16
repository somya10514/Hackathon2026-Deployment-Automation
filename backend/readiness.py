"""Stage 1: Deployment readiness checks (Python dev owns this file)."""
import json

from config import APPROVED_DEPS_FILE, ENV_ORDER, VERSIONS_DIR
from deploy import get_state

REQUIRED_CONFIG_KEYS = ["app", "log_level", "timeout_seconds", "dependencies"]


def readiness_check(request):
    """Return {"ready": bool, "exceptions": [text, ...]}."""
    problems = []
    version, to_env, from_env = request["version"], request["to_env"], request["from_env"]

    # 1. Target environment and promotion order
    if to_env not in ENV_ORDER:
        problems.append(f"Unknown target environment '{to_env}'")
    else:
        expected_from = "build" if to_env == "dev" else ENV_ORDER[ENV_ORDER.index(to_env) - 1]
        if from_env != expected_from:
            problems.append(f"Cannot promote from '{from_env}' to '{to_env}' "
                            f"(must come from '{expected_from}')")
        elif from_env != "build":
            src = get_state(from_env)
            if src["current_version"] != version:
                problems.append(f"{version} is not currently deployed in {from_env} "
                                f"(found: {src['current_version']})")
            elif not src["validated"]:
                problems.append(f"{version} has not passed validation in {from_env}")

    # 2. Version exists and config is valid
    vdir = VERSIONS_DIR / version
    if not vdir.exists():
        problems.append(f"Version {version} does not exist")
    else:
        try:
            cfg = json.loads((vdir / "config.json").read_text())
            missing = [k for k in REQUIRED_CONFIG_KEYS if k not in cfg]
            if missing:
                problems.append(f"Config is missing keys: {', '.join(missing)}")
            # 3. Dependencies must be approved
            approved = json.loads(APPROVED_DEPS_FILE.read_text())
            bad = [d for d in cfg.get("dependencies", []) if d not in approved]
            if bad:
                problems.append(f"Unapproved dependencies: {', '.join(bad)}")
        except (OSError, json.JSONDecodeError) as e:
            problems.append(f"Config file is missing or invalid: {e}")

    # 4. Upstream test results
    failing = [k for k, v in (request.get("test_results") or {}).items() if v != "passed"]
    if failing:
        problems.append(f"Upstream tests not passed: {', '.join(failing)}")

    return {"ready": not problems, "exceptions": problems}
