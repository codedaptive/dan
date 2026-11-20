import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))


@pytest.mark.parametrize(("reviews", "unit", "expected"), [
    ([{"unit": "u", "review": "counted", "verdict": "FAIL"}] * 3, "u", 3),
    ([{"unit": "u", "review": "counted", "verdict": "FAIL"}] * 3 + [{"unit": "u", "review": "counted", "verdict": "PASS"}], "u", 3),
    ([{"unit": "u", "review": "join", "verdict": "FAIL"}, {"unit": "u", "review": "resume", "verdict": "FAIL"}], "u", 0),
    ([{"unit": "u", "review": "counted", "verdict": "FAIL", "security": True}], "u", 0),
    ([{"unit": "a  b", "review": "counted", "verdict": "FAIL"}], " a b ", 1),
    ([{"unit": "other", "review": "counted", "verdict": "FAIL"}], "u", 0),
    ([None, "FAIL", {}, {"unit": "u", "review": "counted"}], "u", 0),
    ([{"unit": 123, "review": "counted", "verdict": "FAIL"}], "123", 1),
])
def test_counted_fails(reviews, unit, expected):
    from review_limit_counted_fails import counted_fails
    assert counted_fails(reviews, unit) == expected


def test_pass_after_spent_grant_does_not_reopen_unit():
    from review_limit_counted_fails import counted_fails
    from review_limit_gate import review_gate
    reviews = [{"unit": "u", "review": "counted", "verdict": "FAIL"}] * 3 + [{"unit": "u", "review": "counted", "verdict": "PASS"}]
    assert counted_fails(reviews, "u") == 3
    assert review_gate(counted_fails(reviews, "u"), 1, 1) == "refuse"
