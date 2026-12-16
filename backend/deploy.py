"""Low-level simulated environments (Talend dev owns this file).

Each environment folder holds, per component:
  environments/<env>/<component>/current/    the running version
  environments/<env>/<component>/previous/   the version before it (for rollback)
  environments/<env>/<component>/state.json  {"current_version", "previous_version", "validated"}

Deploy adapters (backend/adapters.py) call these functions.
"""
import json
import shutil
import sys

from config import COMPONENTS_DIR, ENV_DIR, ENV_ORDER


def _dir(env, app):
    return ENV_DIR / env / app


def get_state(env, app):
    p = _dir(env, app) / "state.json"
    if p.exists():
        return json.loads(p.read_text())
    return {"current_version": None, "previous_version": None, "validated": False}


def save_state(env, app, state):
    d = _dir(env, app)
    d.mkdir(parents=True, exist_ok=True)
    (d / "state.json").write_text(json.dumps(state, indent=2))


def set_validated(env, app, value):
    state = get_state(env, app)
    state["validated"] = value
    save_state(env, app, state)


def deploy(env, app, version, log=None):
    """Copy `version` into the environment. Keeps the old one for rollback."""
    log = log if log is not None else []
    if env not in ENV_ORDER:
        raise ValueError(f"Unknown environment: {env}")
    src = COMPONENTS_DIR / app / "versions" / version
    if not src.exists():
        raise FileNotFoundError(f"Version not found: {app} {version}")

    d = _dir(env, app)
    d.mkdir(parents=True, exist_ok=True)
    current, previous = d / "current", d / "previous"
    state = get_state(env, app)

    if current.exists():
        if previous.exists():
            shutil.rmtree(previous)
        shutil.move(str(current), str(previous))
        state["previous_version"] = state["current_version"]
        log.append(f"Kept {state['previous_version']} as the rollback target")

    shutil.copytree(src, current)
    log.append(f"Copied {app} {version} into {env.upper()}")
    state["current_version"] = version
    state["validated"] = False  # must pass the checks again
    save_state(env, app, state)
    log.append(f"Recorded {version} as the running version of {app} in {env.upper()}")
    return state


def reset_environments():
    """Wipe all environments (used by the demo)."""
    for env in ENV_ORDER:
        env_path = ENV_DIR / env
        if env_path.exists():
            for child in env_path.iterdir():
                if child.is_dir():
                    shutil.rmtree(child, ignore_errors=True)


if __name__ == "__main__":
    if len(sys.argv) != 4:
        print("Usage: python deploy.py <env> <component> <version>")
        sys.exit(1)
    print(deploy(sys.argv[1], sys.argv[2], sys.argv[3]))
