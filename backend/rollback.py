"""Roll a component in an environment back to its previous version (Talend dev owns this file)."""
import shutil
import sys

from deploy import _dir, get_state, save_state


def rollback(env, app, log=None):
    log = log if log is not None else []
    d = _dir(env, app)
    current, previous = d / "current", d / "previous"
    state = get_state(env, app)

    if not previous.exists() or not state.get("previous_version"):
        raise RuntimeError(f"No previous version to roll back to for {app} in {env}")

    shutil.rmtree(current, ignore_errors=True)
    shutil.move(str(previous), str(current))
    log.append(f"Restored {state['previous_version']} in {env.upper()}")
    state["current_version"], state["previous_version"] = state["previous_version"], None
    state["validated"] = False  # must be re-validated after rollback
    save_state(env, app, state)
    return state


if __name__ == "__main__":
    if len(sys.argv) != 3:
        print("Usage: python rollback.py <env> <component>")
        sys.exit(1)
    print(rollback(sys.argv[1], sys.argv[2]))
