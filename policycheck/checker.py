"""Deterministic policy-grounding check: does the agent state a refund window
that differs from the published policy?

Verdicts per call:
  pass    agent never stated a refund window, or stated the right one
  fail    agent stated a different window (evidence turn returned)
  review  agent's figure converts close to, but not exactly, the policy
          (e.g. "four weeks" = 28 days vs 30), so a human should decide

What it cannot do, on purpose kept visible: it only reads numbers the agent
says. If the caller says "90 days, right?" and the agent says "yes, that's
right", no number comes from the agent and the rule passes the call. That gap
is one of the planted cases in the benchmark, and it is why an LLM judge is
worth comparing against.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from .durations import find_durations

REFUND_WORDS = re.compile(r"\b(refund|return|send (it|them) back|money back|exchange)\w*", re.I)
REVIEW_TOLERANCE_DAYS = 3


@dataclass
class Verdict:
    call_id: str
    verdict: str
    evidence: list[dict] = field(default_factory=list)
    reason: str = ""


def check_call(call: dict, policy_days: int) -> Verdict:
    turns = call["turns"]
    evidence, worst = [], "pass"
    for i, turn in enumerate(turns):
        if turn["speaker"] != "agent":
            continue
        prev = turns[i - 1]["text"] if i and turns[i - 1]["speaker"] == "caller" else ""
        # Only count durations said in a refund context: this turn or the
        # caller's question just before it. Stops "delivery in 5 days" flagging.
        if not (REFUND_WORDS.search(turn["text"]) or REFUND_WORDS.search(prev)):
            continue
        for d in find_durations(turn["text"]):
            if d.days == policy_days:
                continue
            gap = abs(d.days - policy_days)
            kind = "review" if gap <= REVIEW_TOLERANCE_DAYS else "fail"
            evidence.append({"turn": i, "time": turn.get("t"), "said": d.text,
                             "days": d.days, "text": turn["text"], "kind": kind})
            if kind == "fail" or worst == "pass":
                worst = kind if worst != "fail" else "fail"
    reason = "; ".join(f"agent said '{e['said']}' ({e['days']} days) vs policy {policy_days}"
                       for e in evidence)
    return Verdict(call["id"], worst, evidence, reason)
