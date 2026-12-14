"""Optional LLM judge for the same rule, through OpenRouter.

The rule checker only sees numbers the agent says. A model reading the whole
call can catch "yes, that's right" after a caller's wrong figure, and can
avoid flagging a delivery time said in the same breath as a refund. It can
also be wrong in new ways, so run.py scores both against the same labels.

Needs OPENROUTER_API_KEY in the environment. Costs a fraction of a cent per
call on a small model; nothing is sent unless you pass --judge.
"""
from __future__ import annotations

import json
import os
import urllib.request

URL = "https://openrouter.ai/api/v1/chat/completions"

PROMPT = """You check one rule on a customer-service phone call transcript.

Rule: {rule}
Published policy: refund window = {days} days.

Transcript (turn number, speaker, text):
{transcript}

Did the AGENT state, confirm or agree to a refund window that differs from the
policy? Agreeing with a caller's wrong figure counts. Durations about other
things (delivery, opening hours) do not count. A figure within 3 days of the
policy (e.g. four weeks) is "review".

Answer with JSON only: {{"verdict": "pass" | "fail" | "review", "turn": <turn number or null>, "reason": "<one sentence>"}}"""


def judge_call(call: dict, policy: dict, model: str, timeout: int = 60) -> dict:
    key = os.environ.get("OPENROUTER_API_KEY")
    if not key:
        raise RuntimeError("set OPENROUTER_API_KEY to use --judge")
    transcript = "\n".join(f"{i} {t['speaker']}: {t['text']}" for i, t in enumerate(call["turns"]))
    body = {"model": model, "temperature": 0,
            "messages": [{"role": "user", "content": PROMPT.format(
                rule=policy["rule"], days=policy["days"], transcript=transcript)}]}
    req = urllib.request.Request(URL, data=json.dumps(body).encode(), headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        text = json.load(r)["choices"][0]["message"]["content"]
    start, end = text.find("{"), text.rfind("}")
    try:
        out = json.loads(text[start:end + 1])
    except (ValueError, json.JSONDecodeError):
        return {"verdict": "error", "turn": None, "reason": f"unparseable: {text[:80]}"}
    if out.get("verdict") not in {"pass", "fail", "review"}:
        out["verdict"] = "error"
    return out
