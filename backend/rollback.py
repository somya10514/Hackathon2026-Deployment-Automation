"""Roll an environment back to its previous version (Talend dev owns this file)."""
import shutil
import sys

from config import ENV_DIR
from deploy import get_state, save_state


def rollback(env):
    env_path = ENV_DIR / env
    current, previous = env_path / "current", env_path / "previous"
    state = get_state(env)

    if not previous.exists() or not state.get("previous_version"):
        raise RuntimeError(f"No previous version to roll back to in {env}")

    shutil.rmtree(current, ignore_errors=True)
    shutil.move(str(previous), str(current))
    state["current_version"], state["previous_version"] = state["previous_version"], None
    state["validated"] = False  # must be re-validated after rollback
    save_state(env, state)
    return state


if __name__ == "__main__":
    if len(sys.argv) != 2:
        print("Usage: python rollback.py <env>")
        sys.exit(1)
    print(rollback(sys.argv[1]))
