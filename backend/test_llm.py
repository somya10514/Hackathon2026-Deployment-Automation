"""Check the Amethyst connection. Usage: python backend/test_llm.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import llm  # noqa: E402


def main():
    print("URL set:    ", bool(llm.AMETHYST_URL))
    print("Key set:    ", bool(llm.AMETHYST_API_KEY))
    print("Header:     ", llm.AUTH_HEADER, "| prefix:", repr(llm.AUTH_PREFIX))
    print("Format:     ", llm.REQUEST_FORMAT)

    print("\n1) Plain call...")
    text = llm.ask_llm("Reply with exactly the word: pong")
    if text is None:
        print("   FAILED ->", llm.last_error())
        print("   (The demo still works using the rule-based fallback.)")
        return 1
    print("   OK ->", text.strip()[:100])

    print("\n2) Risk assessment through Amethyst...")
    request = {"app": "sample-app", "version": "v1.2", "from_env": "build", "to_env": "prod",
               "config_changes": ["db_pool_size added"], "dependencies": ["flask"]}
    risk = llm.assess_risk(request, [])
    print("  ", risk)

    print("\n3) Rollback advice through Amethyst...")
    smoke = {"passed": False, "checks": [{"name": "health", "passed": False, "detail": "HTTP 500"}]}
    print("  ", llm.recommend_rollback(request, smoke))
    return 0


if __name__ == "__main__":
    sys.exit(main())
