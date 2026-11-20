import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from review_limit_brief import review_brief


@pytest.mark.parametrize(("prompt", "expected"), [
    ("Unit: hooks\nReview it.", ("hooks", "unit")),
    ("Unit: a b\nReview: join", ("a b", "join")),
    ("Review: resume\nUnit: x", ("x", "resume")),
    ("  Unit: x  \n Review: ReSuMe  ", ("x", "resume")),
    ("Unit:   \n", (None, "unit")),
    ("no unit here", (None, "unit")),
    ("Unit: x\nReview: later", ("x", "unit")),
    ("Unit: x\nUnit: y", ("x", "unit")),
    ("Unit: \nUnit: y", (None, "unit")),
    ("Unit: x\nReview: join extra", ("x", "unit")),
])
def test_review_brief_lines(prompt, expected):
    assert review_brief(prompt) == expected
