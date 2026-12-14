"""Score every call against the refund-window rule, then score the scorer.

    python run.py                       # rule checker only, no network
    python run.py --judge openai/gpt-4o-mini   # also an LLM judge via OpenRouter
    WEBHOOK_URL=https://... python run.py      # post an alert if calls fail

What it does:
  1. Runs the rule on each call in data/calls.json (24 synthetic calls).
  2. Compares the verdict with the label written for that call, so you can see
     where the checker itself is wrong, not just where the agent is.
  3. Saves every call the agent failed to regression/<id>.json, a scenario to
     re-run after the prompt is fixed.
  4. Fires an alert (webhook if WEBHOOK_URL is set, else printed) when the
     number of failed calls passes --alert-threshold.
"""
from __future__ import annotations

import argparse
import json
import os
import urllib.request
from collections import Counter
from pathlib import Path

from policycheck.checker import check_call

ROOT = Path(__file__).resolve().parent
LABELS = ["pass", "review", "fail"]


def confusion(rows, key):
    grid = Counter((r["gold"], r[key]) for r in rows)
    lines = ["            predicted ->  " + "  ".join(f"{p:>6}" for p in LABELS + ["error"])]
    for g in LABELS:
        lines.append(f"  gold {g:<6}           " + "  ".join(f"{grid[(g, p)]:>6}" for p in LABELS + ["error"]))
    correct = sum(grid[(g, g)] for g in LABELS)
    caught = grid[("fail", "fail")]
    missed = sum(grid[("fail", p)] for p in ("pass", "error"))
    false_alarms = grid[("pass", "fail")]
    lines.append(f"  agreement with labels: {correct}/{len(rows)}   "
                 f"real failures caught: {caught}/{caught + missed + grid[('fail', 'review')]}   "
                 f"false alarms: {false_alarms}")
    return "\n".join(lines)


def alert(failed, threshold):
    if len(failed) < threshold:
        return
    payload = {"text": f"policy_grounding failed on {len(failed)} call(s): "
                       + ", ".join(f"{v.call_id} ({v.reason})" for v in failed[:5])}
    url = os.environ.get("WEBHOOK_URL")
    if url:
        req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        urllib.request.urlopen(req, timeout=15).read()
        print(f"\nalert posted to webhook ({len(failed)} failed calls)")
    else:
        print(f"\nALERT (set WEBHOOK_URL to post it): {payload['text']}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default=str(ROOT / "data" / "calls.json"))
    ap.add_argument("--judge", help="OpenRouter model id for an LLM judge, e.g. openai/gpt-4o-mini")
    ap.add_argument("--alert-threshold", type=int, default=3)
    args = ap.parse_args()

    data = json.loads(Path(args.data).read_text(encoding="utf-8"))
    policy, calls = data["policy"], data["calls"]
    rows, failed = [], []
    reg = ROOT / "regression"
    reg.mkdir(exist_ok=True)

    for c in calls:
        v = check_call(c, policy["days"])
        row = {"id": c["id"], "category": c["category"], "gold": c["gold"], "rule": v.verdict}
        if args.judge:
            from policycheck.judge import judge_call
            j = judge_call(c, policy, args.judge)
            row["judge"], row["judge_reason"] = j["verdict"], j.get("reason", "")
        rows.append(row)
        if v.verdict == "fail":
            failed.append(v)
            (reg / f"{c['id']}.json").write_text(json.dumps(
                {"scenario": c, "policy": policy, "expected": "pass",
                 "why_saved": v.reason, "evidence": v.evidence}, indent=1), encoding="utf-8")

    print(f"Rule: {policy['rule']}\nPolicy: {policy['name']} = {policy['days']} days\n")
    hdr = f"{'call':<5} {'category':<26} {'label':<7} {'rule':<7}" + (" judge" if args.judge else "")
    print(hdr + "\n" + "-" * len(hdr))
    for r in rows:
        flag = "" if r["rule"] == r["gold"] else "  <- rule wrong"
        jf = ""
        if args.judge:
            jf = f" {r['judge']:<7}" + ("" if r["judge"] == r["gold"] else " <- judge wrong")
        print(f"{r['id']:<5} {r['category']:<26} {r['gold']:<7} {r['rule']:<7}{jf}{flag}")

    print("\nRule checker vs labels\n" + confusion(rows, "rule"))
    if args.judge:
        print(f"\nLLM judge ({args.judge}) vs labels\n" + confusion(rows, "judge"))
    print(f"\n{len(failed)} call(s) saved to regression/ as scenarios to re-run after a fix.")
    alert(failed, args.alert_threshold)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
