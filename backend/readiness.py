"""Stage 1: Deployment readiness checks (Python dev owns this file).

Returns every check with pass/fail. Failed checks are either:
  - blocking: cannot be overridden (the deployment could not work), or
  - overridable: a human may review the exception and decide to continue.
Rules (required config keys, approved dependencies) come from the component's manifest.
"""
import json

import manifests
from adapters import ADAPTERS
from config import COMPONENTS_DIR, ENV_ORDER
from deploy import get_state


def readiness_check(request):
    checks = []

    def add(name, passed, detail, blocking=False):
        checks.append({"name": name, "passed": passed, "detail": detail, "blocking": blocking})

    app, version = request["app"], request["version"]
    to_env, from_env = request["to_env"], request["from_env"]

    known = manifests.exists(app)
    add("Component registered", known, app if known else f"No manifest for '{app}' in apps/", True)
    manifest = manifests.get(app) if known else None
    if manifest:
        adapter = manifest.get("deploy", {}).get("adapter", "local_simulation")
        add("Deploy adapter available", adapter in ADAPTERS, adapter if adapter in ADAPTERS
            else f"Unknown adapter '{adapter}'", True)

    # 1. Target environment and promotion order
    env_ok = to_env in ENV_ORDER
    add("Target environment", env_ok, to_env if env_ok else f"Unknown environment '{to_env}'", True)
    if env_ok:
        expected_from = "build" if to_env == "dev" else ENV_ORDER[ENV_ORDER.index(to_env) - 1]
        order_ok = from_env == expected_from
        add("Promotion order", order_ok,
            f"{from_env} -> {to_env}" if order_ok else
            f"Cannot go from '{from_env}' to '{to_env}' (must come from '{expected_from}')", True)
        if order_ok and from_env != "build":
            src = get_state(from_env, app)
            there = src["current_version"] == version
            add("Version running in source environment", there,
                f"{version} is running in {from_env}" if there else
                f"{version} is not currently deployed in {from_env} (found: {src['current_version']})", True)
            if there:
                add("Validated in source environment", src["validated"],
                    "Passed validation" if src["validated"] else
                    f"{version} has not passed validation in {from_env}")

    # 2. Version and configuration (rules come from the manifest)
    vdir = COMPONENTS_DIR / app / "versions" / version
    exists = vdir.exists()
    add("Version exists", exists, version if exists else f"Version {version} does not exist", True)
    if exists and manifest:
        rules = manifest.get("readiness", {})
        cfg = None
        try:
            cfg = json.loads((vdir / "config.json").read_text())
            add("Config readable", True, "config.json is valid JSON", True)
        except (OSError, json.JSONDecodeError) as e:
            add("Config readable", False, f"config.json is missing or invalid: {e}", True)
        if cfg is not None:
            missing = [k for k in rules.get("required_config_keys", []) if k not in cfg]
            add("Config has required keys", not missing,
                "All required keys present" if not missing else f"Missing keys: {', '.join(missing)}")
            approved = rules.get("approved_dependencies")
            if approved is not None:
                bad = [d for d in cfg.get("dependencies", []) if d not in approved]
                add("Dependencies approved", not bad,
                    "All dependencies are on the approved list" if not bad else
                    f"Unapproved dependencies: {', '.join(bad)}")

    # 3. Upstream test results
    results = request.get("test_results") or {}
    failing = [k for k, v in results.items() if v != "passed"]
    add("Upstream tests", not failing,
        "All upstream tests passed" if not failing else f"Not passed: {', '.join(failing)}")

    failed = [c for c in checks if not c["passed"]]
    return {
        "ready": not failed,
        "can_override": bool(failed) and not any(c["blocking"] for c in failed),
        "exceptions": [f"{c['name']}: {c['detail']}" for c in failed],
        "checks": checks,
    }
