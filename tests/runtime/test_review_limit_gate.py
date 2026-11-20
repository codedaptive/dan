import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share/claude-hooks"))


@pytest.mark.parametrize(("fails", "grants", "spent", "expected"), [
    (2, 0, 0, "allow"),
    (3, 0, 0, "refuse"),
    (3, 1, 0, "spend"),
    (4, 1, 1, "refuse"),
    (3, 2, 1, "spend"),
    (0, 0, 5, "allow"),
])
def test_review_gate(fails, grants, spent, expected):
    from review_limit_gate import review_gate
    assert review_gate(fails, grants, spent) == expected
