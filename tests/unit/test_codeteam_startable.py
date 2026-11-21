import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_startable import startable  # noqa: E402


@pytest.mark.parametrize("extra, busy, holds, warm, expected", [
    ({"port": "rust"}, set(), {}, set(), True),
    ({}, set(), {"dev": "swap"}, set(), False),
    ({"class": "full"}, set(), {"dev": "swap"}, set(), True),
    ({"cost": None}, set(), {}, set(), False),
    ({"cost": 0}, set(), {}, set(), True),
    ({"warm_lock": "/wt/a/.warm"}, set(), {}, {"/wt/a/.warm"}, False),
    ({"port": "rust"}, {("/wt/a", "rust")}, {}, set(), False),
    ({"port": "rust"}, {("/wt/a", "swift"), ("/wt/b", "rust")}, {}, set(), True),
    ({}, {("/wt/a", None)}, {}, set(), True),
], ids=["free", "class-held", "other-class", "unpriced", "zero-cost", "warm-lock",
        "same-worktree-port", "other-worktree-port", "no-port"])
def test_startable(extra, busy, holds, warm, expected):
    job = {"class": "dev", "cost": 1, "worktree": "/wt/a", **extra}
    assert startable(job, busy, holds.get, lambda lock: lock in warm, lambda item: item.get("port")) is expected
