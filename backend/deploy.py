"""Deploy a version into a simulated environment (Talend dev owns this file).

Each environment folder holds:
  current/     the running version
  previous/    the version before it (used for rollback)
  state.json   {"current_version", "previous_version", "validated"}
"""
import json
import shutil
import sys

from config import ENV_DIR, ENV_ORDER, VERSIONS_DIR


def _state_path(env):
    return ENV_DIR / env / "state.json"


def get_state(env):
    p = _state_path(env)
    if p.exists():
        return json.loads(p.read_text())
    return {"current_version": None, "previous_version": None, "validated": False}


def save_state(env, state):
    _state_path(env).write_text(json.dumps(state, indent=2))


def set_validated(env, value):
    state = get_state(env)
    state["validated"] = value
    save_state(env, state)


def deploy(env, version, log=None):
    """Copy `version` into the environment. Keeps the old one for rollback.

    `log` (optional list) receives human-readable step descriptions.
    """
    log = log if log is not None else []
    if env not in ENV_ORDER:
        raise ValueError(f"Unknown environment: {env}")
    src = VERSIONS_DIR / version
    if not src.exists():
        raise FileNotFoundError(f"Version not found: {version}")

    env_path = ENV_DIR / env
    env_path.mkdir(parents=True, exist_ok=True)
    current, previous = env_path / "current", env_path / "previous"
    state = get_state(env)

    if current.exists():
        if previous.exists():
            shutil.rmtree(previous)
        shutil.move(str(current), str(previous))
        state["previous_version"] = state["current_version"]
        log.append(f"Kept {state['previous_version']} as the rollback target")

    shutil.copytree(src, current)
    log.append(f"Copied {version} into {env.upper()}")
    state["current_version"] = version
    state["validated"] = False  # must pass smoke tests again
    save_state(env, state)
    log.append(f"Recorded {version} as the running version of {env.upper()}")
    return state


def reset_environments():
    """Wipe all environments (used by the demo)."""
    for env in ENV_ORDER:
        for sub in ("current", "previous"):
            shutil.rmtree(ENV_DIR / env / sub, ignore_errors=True)
        _state_path(env).unlink(missing_ok=True)


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python deploy.py <env> <version>")
        sys.exit(1)
    print(deploy(sys.argv[1], sys.argv[2]))
