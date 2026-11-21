import sys
from collections import Counter
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_pool_admits import pool_admits  # noqa: E402


SHARES = {"land": (2, 0), "full": (1, 1), "post": (1, 2), "pre": (1, 2), "dev": (1, 0)}


@pytest.mark.parametrize("cls, heads, running, used, expected", [
    ("dev", {"dev": {"cost": 4}}, {}, 10, True),
    ("dev", {"dev": {"cost": 2}}, {"dev": 1}, 6, True),
    ("dev", {"dev": {"cost": 2}}, {"dev": 1}, 7, False),
    ("dev", {"dev": {"cost": 1}, "full": {"cost": 4}}, {"dev": 1}, 4, False),
    ("dev", {"dev": {"cost": 1}, "full": {"cost": 4}}, {"dev": 1}, 3, True),
    ("dev", {"dev": {"cost": 1}, "full": {"cost": 4}}, {"dev": 1, "full": 1}, 7, True),
    ("dev", {"dev": {"cost": 1}}, {"dev": 7}, 7, True),
    ("post", {"post": {"cost": 1}}, {"post": 2}, 2, False),
    ("post", {"post": {"cost": 1}}, {"post": 1}, 1, True),
], ids=["guaranteed", "exact-budget", "over-budget", "reserved-over", "reserved-fits",
        "at-share", "no-ceiling", "ceiling-reached", "under-ceiling"])
def test_pool_admits(cls, heads, running, used, expected):
    assert pool_admits(cls, heads, Counter(running), used, SimpleNamespace(shares=SHARES, budget=8)) is expected
