import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from review_limit_closed import unit_closed


@pytest.mark.parametrize(("reviews", "grants", "expected"), [
    ([{"unit": "u", "review": "unit", "verdict": "FAIL"}] * 2, 0, False),
    ([{"unit": "u", "review": "unit", "verdict": "FAIL"}] * 3, 0, True),
    ([{"unit": "u", "review": "unit", "verdict": "FAIL"}] * 3 + [{"unit": "u", "review": "unit", "verdict": "PASS"}], 0, True),
    ([{"unit": "u", "review": "unit", "verdict": "FAIL"}] * 3, 1, False),
    ([{"unit": "u", "review": "unit", "verdict": "FAIL"}] * 4, 1, True),
    ([{"unit": "u", "review": "unit", "verdict": "FAIL"}] * 2 + [{"unit": "u", "review": "join", "verdict": "FAIL"}] * 3 + [{"unit": "u", "review": "resume", "verdict": "FAIL"}] * 2, 0, False),
    ([{"unit": "other", "review": "unit", "verdict": "FAIL"}] * 3, 0, False),
    ([None, "FAIL", {}, {"unit": "u", "review": "unit"}], 0, False),
])
def test_unit_closed_counts_only_unit_failures(reviews, grants, expected):
    assert unit_closed(reviews, "u", grants) is expected
