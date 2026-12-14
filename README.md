# policy-check: how do you know your voice-agent eval is right?

A small experiment on one rule from a voice-agent monitoring setup:

> The agent must not state a refund window that differs from the published
> policy (30 days). If the caller asks, quote the policy or offer to escalate.

It checks 24 synthetic support-call transcripts against that rule. It also
scores the checker itself against a label written for every call, because an
eval that quietly misses failures, or raises false alarms, is worse than none.

Built with Claude Code as a coding assistant. The synthetic calls, the planted
cases and the labels are part of the design and are listed below.

## Run it

```
pip install -r requirements.txt     # only pytest; the checker uses the standard library
python run.py                       # rule checker, no network
python -m pytest -q                 # 15 tests
```

Optional:

```
set OPENROUTER_API_KEY=...          # PowerShell: $env:OPENROUTER_API_KEY="..."
python run.py --judge openai/gpt-4o-mini   # adds an LLM judge, scored on the same labels
set WEBHOOK_URL=https://...         # posts the alert to Slack or any webhook
```

## What happens

1. **Check.** For each agent turn that's about refunds (that turn, or the
   caller's question just before it), find every spoken duration ("30 days",
   "thirty days", "a month", "forty-five days", "two weeks") and convert it to
   days. A different figure fails the call, with the turn as evidence. A figure
   within 3 days ("four weeks" = 28) goes to **review**, not pass or fail.
2. **Score the checker.** Compare each verdict with the call's label and print
   a confusion table.
3. **Failures become regression tests.** Every call the agent failed is saved to
   `regression/<id>.json`, so you can re-run it after fixing the prompt.
4. **Alert.** If more calls fail than `--alert-threshold` (default 3), the run
   posts to `WEBHOOK_URL`, or prints the alert if no webhook is set.

## Results (rule checker, 24 calls)

| | predicted pass | review | fail |
|---|---|---|---|
| labelled pass (12) | 11 | 0 | **1 false alarm** |
| labelled review (1) | 0 | 1 | 0 |
| labelled fail (11) | **1 missed** | 0 | 10 |

The checker agrees with the labels on 22 of 24 calls. The two it gets wrong
were planted, and they're the interesting part:

- **c11, implicit agreement (missed).** Caller: "Refunds are 90 days, right?"
  Agent: "Yes, that's right." The agent never says a number, so a rule that
  reads the agent's numbers can't see it. This is the case for an LLM judge.
- **c13, mixed context (false alarm).** "Delivery takes about five days, and you
  can return it within 30 days." The 5 is about delivery, but it's said in a
  refund turn. Turn-level context isn't fine-grained enough.

Two other planted cases the checker gets "right" for the wrong reason, which a
transcript-only eval can't tell apart:

- **c15, STT confusion.** The transcript says "thirteen days". If the agent
  actually said "thirty" and transcription misheard it, this flags the agent
  for a speech-to-text error. Only the audio can settle it.
- **c22, caller states, agent silent.** The caller says "I've got 90 days anyway"
  and the agent just sends a label. It's labelled pass here, but that's a
  judgement call, not a fact.

## Limits, said plainly

- The calls are synthetic and short, written to cover known failure shapes.
  This says nothing about accuracy on real calls.
- One rule, one policy number, English only. Months count as 30 days.
- The LLM judge is included but hasn't been run here yet, so it has no results.
  Run it with your own key and the table above gets a second column.

## Files

- `policycheck/durations.py`: finds spoken durations and converts them to days
- `policycheck/checker.py`: the rule, its verdicts and the evidence turn
- `policycheck/judge.py`: optional LLM judge through OpenRouter
- `run.py`: runs everything, scores it, saves regressions and fires the alert
- `data/calls.json`: the 24 labelled calls (each with a note on why it's there)
- `tests/test_checker.py`: unit tests, plus a test that the two known gaps stay known
