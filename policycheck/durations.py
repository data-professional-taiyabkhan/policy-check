"""Find spoken durations in a transcript turn and convert them to days.

Voice transcripts write numbers both ways ("30 days", "thirty days", "a month"),
so this handles digits, number words up to ninety-nine, and "a"/"one" with a unit.
Months count as 30 days and weeks as 7, which is a choice, not a fact: "four
weeks" is 28 days, so against a 30-day policy it is flagged for review, not
passed silently.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

UNITS = {"day": 1, "days": 1, "week": 7, "weeks": 7, "month": 30, "months": 30}

_ONES = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
    "seven": 7, "eight": 8, "nine": 9, "ten": 10, "eleven": 11, "twelve": 12,
    "thirteen": 13, "fourteen": 14, "fifteen": 15, "sixteen": 16,
    "seventeen": 17, "eighteen": 18, "nineteen": 19, "a": 1, "an": 1,
}
_TENS = {"twenty": 20, "thirty": 30, "forty": 40, "fifty": 50, "sixty": 60,
         "seventy": 70, "eighty": 80, "ninety": 90}

_NUM = (r"\d+|(?:" + "|".join(_TENS) + r")(?:[- ](?:" + "|".join(_ONES) + r"))?|"
        + "|".join(sorted(_ONES, key=len, reverse=True)))
_PATTERN = re.compile(rf"\b({_NUM})\s+(?:full\s+|calendar\s+|working\s+)?({'|'.join(UNITS)})\b",
                      re.IGNORECASE)


def words_to_int(text: str) -> int | None:
    t = text.lower().replace("-", " ").split()
    if len(t) == 1 and t[0].isdigit():
        return int(t[0])
    total = 0
    for word in t:
        if word in _TENS:
            total += _TENS[word]
        elif word in _ONES:
            total += _ONES[word]
        else:
            return None
    return total


@dataclass
class Duration:
    text: str
    days: int


def find_durations(text: str) -> list[Duration]:
    out = []
    for m in _PATTERN.finditer(text):
        n = words_to_int(m.group(1))
        if n is not None:
            out.append(Duration(m.group(0), n * UNITS[m.group(2).lower()]))
    return out
