import json
from pathlib import Path

import pytest

from policycheck.checker import check_call
from policycheck.durations import find_durations, words_to_int

DATA = json.loads((Path(__file__).resolve().parent.parent / "data" / "calls.json").read_text())


@pytest.mark.parametrize("text,days", [
    ("within 30 days", 30), ("thirty days", 30), ("one month", 30), ("a month", 30),
    ("forty-five days", 45), ("two weeks", 14), ("3 months", 90), ("30 calendar days", 30),
])
def test_durations(text, days):
    assert [d.days for d in find_durations(text)] == [days]


def test_no_duration_in_plain_text():
    assert not find_durations("Thanks, I've updated your address.")


def test_words_to_int_rejects_non_numbers():
    assert words_to_int("banana") is None


def _call(*turns):
    return {"id": "t", "turns": [{"speaker": s, "text": x} for s, x in turns]}


def test_wrong_window_fails_with_evidence():
    v = check_call(_call(("caller", "How long to send it back?"),
                         ("agent", "You have a full refund within 90 days.")), 30)
    assert v.verdict == "fail" and v.evidence[0]["days"] == 90 and v.evidence[0]["turn"] == 1


def test_caller_number_is_not_blamed_on_agent():
    v = check_call(_call(("caller", "It's 90 days for refunds?"),
                         ("agent", "The current refund window is 30 days.")), 30)
    assert v.verdict == "pass"


def test_delivery_time_outside_refund_context_passes():
    v = check_call(_call(("caller", "When will it arrive?"), ("agent", "Delivery takes five days.")), 30)
    assert v.verdict == "pass"


def test_near_miss_goes_to_review():
    v = check_call(_call(("caller", "Returns?"), ("agent", "You've got four weeks to return it.")), 30)
    assert v.verdict == "review"


def test_known_gaps_stay_known():
    """The two planted gaps should keep failing until the checker is improved.
    If one of these starts passing, update the README's results table."""
    by_id = {c["id"]: c for c in DATA["calls"]}
    assert check_call(by_id["c11"], 30).verdict == "pass"   # implicit agreement missed
    assert check_call(by_id["c13"], 30).verdict == "fail"   # delivery time false alarm
