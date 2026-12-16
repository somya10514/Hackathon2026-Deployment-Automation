"""The only file that talks to the LLM (Python dev owns this file).

Without Amethyst settings, simple rules answer instead, so everything still runs.
Configure Amethyst in the .env file at the project root (see .env.example).
Check the connection with:  python backend/test_llm.py
"""
import json
import os
import re
from pathlib import Path

import requests


def _load_env():
    """Tiny .env loader (KEY=value per line) so we need no extra package."""
    env_file = Path(__file__).resolve().parent.parent / ".env"
    if not env_file.exists():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            key, value = line.split("=", 1)
            os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_env()

AMETHYST_URL = os.getenv("AMETHYST_URL")
AMETHYST_API_KEY = os.getenv("AMETHYST_API_KEY")
AMETHYST_MODEL = os.getenv("AMETHYST_MODEL", "")
# How to send the key: header name and optional prefix (e.g. "Authorization" + "Bearer",
# or "api-key" with an empty prefix).
AUTH_HEADER = os.getenv("AMETHYST_AUTH_HEADER", "Authorization")
AUTH_PREFIX = os.getenv("AMETHYST_AUTH_PREFIX", "Bearer")
# "chat" = {"messages":[{"role":"user","content":...}]}  (OpenAI-style, most common)
# "prompt" = {"prompt": ...}
REQUEST_FORMAT = os.getenv("AMETHYST_REQUEST_FORMAT", "chat")
TIMEOUT = int(os.getenv("AMETHYST_TIMEOUT", "30"))
# Corporate networks sometimes need a CA bundle path, or "false" to skip (not advised).
VERIFY = os.getenv("AMETHYST_VERIFY_SSL", "true")


def _build_payload(prompt):
    if REQUEST_FORMAT == "prompt":
        payload = {"prompt": prompt}
    else:
        payload = {"messages": [{"role": "user", "content": prompt}]}
    if AMETHYST_MODEL:
        payload["model"] = AMETHYST_MODEL
    return payload


def _extract_text(data):
    """Find the answer text in the common response shapes."""
    if isinstance(data, dict):
        if data.get("choices"):  # OpenAI-style
            ch = data["choices"][0]
            return (ch.get("message") or {}).get("content") or ch.get("text")
        if isinstance(data.get("content"), list) and data["content"]:  # Anthropic-style
            return data["content"][0].get("text")
        for key in ("text", "response", "output", "answer", "result", "content"):
            if isinstance(data.get(key), str):
                return data[key]
    raise ValueError(f"Unrecognised response shape: {str(data)[:200]}")


def _call_amethyst(prompt):
    headers = {"Content-Type": "application/json",
               AUTH_HEADER: f"{AUTH_PREFIX} {AMETHYST_API_KEY}".strip()}
    verify = False if VERIFY.lower() == "false" else (True if VERIFY.lower() == "true" else VERIFY)
    resp = requests.post(AMETHYST_URL, headers=headers, json=_build_payload(prompt),
                         timeout=TIMEOUT, verify=verify)
    resp.raise_for_status()
    return _extract_text(resp.json())


def _parse_json(text):
    """Parse JSON from a model reply, tolerating ```json fences and extra words."""
    text = re.sub(r"^```(?:json)?|```$", "", text.strip(), flags=re.MULTILINE).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        match = re.search(r"\{.*\}", text, re.DOTALL)
        if match:
            return json.loads(match.group(0))
        raise


def last_error():
    return _last_error


_last_error = None


def ask_llm(prompt):
    """Return the model's text, or None if Amethyst is not configured / fails."""
    global _last_error
    if not (AMETHYST_URL and AMETHYST_API_KEY):
        _last_error = "AMETHYST_URL / AMETHYST_API_KEY not set"
        return None
    try:
        _last_error = None
        return _call_amethyst(prompt)
    except Exception as e:
        _last_error = f"{type(e).__name__}: {e}"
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
            data = _parse_json(text)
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
            data = _parse_json(text)
            if isinstance(data.get("rollback"), bool) and data.get("reason"):
                return data
        except Exception:
            pass
    return fallback
