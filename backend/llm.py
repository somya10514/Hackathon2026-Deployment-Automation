"""The only file that talks to the LLM (Python dev owns this file).

Right now Amethyst is MOCKED with simple rules, so everything runs without access.
When you have the Amethyst details, set AMETHYST_URL and AMETHYST_API_KEY in your
.env / environment and adjust `_call_amethyst` to Amethyst's real request format.
If the call fails, the code falls back to the rule-based answer.
"""
import json
import os

import requests

AMETHYST_URL = os.getenv("AMETHYST_URL")
AMETHYST_API_KEY = os.getenv("AMETHYST_API_KEY")


def _call_amethyst(prompt):
    # TODO: adapt to Amethyst's real request/response format.
    resp = requests.post(
        AMETHYST_URL,
        headers={"Authorization": f"Bearer {AMETHYST_API_KEY}"},
        json={"prompt": prompt},
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["text"]


def ask_llm(prompt):
    """Return the model's text, or None if Amethyst is not configured / fails."""
    if not (AMETHYST_URL and AMETHYST_API_KEY):
        return None
    try:
        return _call_amethyst(prompt)
    except Exception:
        return None


def _rule_based_risk(request, history):
    reasons, score = [], 0
    if request["to_env"] == "prod":
        score += 2
        reasons.append("target is PROD")
    if request.get("config_changes"):
        n = len(request["config_changes"])
        score += 1 if n < 3 else 2
        reasons.append(f"{n} config change(s)")
    if len(request.get("dependencies") or []) > 2:
        score += 1
        reasons.append("several dependencies")
    failures = [h for h in history if h["status"] in ("FAILED", "ROLLED_BACK")]
    if failures:
        score += 2
        reasons.append(f"{len(failures)} earlier failed deployment(s) of this app")
    level = "LOW" if score <= 1 else "MEDIUM" if score <= 3 else "HIGH"
    return level, reasons


def assess_risk(request, history):
    """Return {"risk_level", "summary"} for the approval request."""
    level, reasons = _rule_based_risk(request, history)
    fallback = {
        "risk_level": level,
        "summary": (f"{level} risk to deploy {request['app']} {request['version']} to "
                    f"{request['to_env'].upper()}. Factors: "
                    f"{', '.join(reasons) if reasons else 'no notable risk factors'}."),
    }
    prompt = ("You are a deployment risk assessor. Reply ONLY with JSON "
              '{"risk_level":"LOW|MEDIUM|HIGH","summary":"..."}.\n'
              f"Request: {json.dumps(request, default=str)}\n"
              f"Recent history of this app: {json.dumps(history[-5:], default=str)}")
    text = ask_llm(prompt)
    if text:
        try:
            data = json.loads(text)
            if data.get("risk_level") in ("LOW", "MEDIUM", "HIGH") and data.get("summary"):
                return data
        except Exception:
            pass
    return fallback


def recommend_rollback(request, smoke_result):
    """Return {"rollback": bool, "reason": str} after post-deployment checks."""
    failed = [c for c in smoke_result["checks"] if not c["passed"]]
    fallback = {
        "rollback": bool(failed),
        "reason": ("; ".join(f"{c['name']} check failed ({c['detail']})" for c in failed)
                   or "All post-deployment checks passed."),
    }
    if failed:
        fallback["reason"] += ". Recommend rolling back to the previous version."
    prompt = ("You are a deployment safety assistant. Reply ONLY with JSON "
              '{"rollback":true|false,"reason":"..."}.\n'
              f"Deployment: {json.dumps(request, default=str)}\n"
              f"Post-deployment checks: {json.dumps(smoke_result)}")
    text = ask_llm(prompt)
    if text:
        try:
            data = json.loads(text)
            if isinstance(data.get("rollback"), bool) and data.get("reason"):
                return data
        except Exception:
            pass
    return fallback
