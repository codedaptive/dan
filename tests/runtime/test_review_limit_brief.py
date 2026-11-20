import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))
from review_limit_brief import review_brief


@pytest.mark.parametrize(("prompt", "expected"), [
    ("Unit: hooks\nReview it.", ("hooks", "counted")),
    ("Unit: a b\nReview: join", ("a b", "join")),
    ("Unit:  a   b \n", ("a b", "counted")),
    ("Unit: a\t b\nReview: resume", ("a b", "resume")),
    ("Review: resume\nUnit: x", ("x", "resume")),
    ("  Unit: x  \n Review: ReSuMe  ", ("x", "resume")),
    ("Unit:   \n", (None, "counted")),
    ("no unit here", (None, "counted")),
    ("Unit: x\nReview: later", ("x", "counted")),
    ("Unit: x\nUnit: y", ("x", "counted")),
    ("Unit: \nUnit: y", (None, "counted")),
    ("Unit: x\nReview: join extra", ("x", "counted")),
])
def test_review_brief_lines(prompt, expected):
    assert review_brief(prompt) == expected
