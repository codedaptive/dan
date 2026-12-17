# codechi:test zut
import pytest

from dan.paths.worktree import startable
from dan.paths.worktree import tree_busy


@pytest.mark.parametrize("jobs, job, expected", [
    ([{"state": "running", "worktree": "/wt/a", "port": "rust"}],
     {"worktree": "/wt/a", "port": "rust"}, True),
    ([{"state": "running", "worktree": "/wt/a", "port": "swift"}],
     {"worktree": "/wt/a", "port": "rust"}, False),
    ([{"state": "running", "worktree": "/wt/b", "port": "rust"}],
     {"worktree": "/wt/a", "port": "rust"}, False),
    ([{"state": "running", "worktree": "/wt/a"}], {"worktree": "/wt/a"}, True),
    ([{"state": "running", "worktree": "/wt/b"}], {"worktree": "/wt/a"}, False),
    ([{"state": "queued", "worktree": "/wt/a"}], {"worktree": "/wt/a"}, False),
    ([{"state": "running", "worktree": "/wt/a", "port": "rust"}],
     {"worktree": "/wt/a", "port": "*"}, True),
    ([{"state": "running", "worktree": "/wt/a", "port": "*"}],
     {"worktree": "/wt/a", "port": "rust"}, True),
    ([{"state": "running", "worktree": "/wt/a", "port": "*"}],
     {"worktree": "/wt/a", "port": "*"}, True),
    ([{"state": "running", "worktree": "/wt/b", "port": "rust"}],
     {"worktree": "/wt/a", "port": "*"}, False),
], ids=["ported-same-tree-port", "ported-other-port", "ported-other-tree", "portless-same-tree",
        "portless-other-tree", "queued-same-tree", "star-vs-ported", "ported-vs-star",
        "star-vs-star", "star-other-tree"])
def test_tree_busy(jobs, job, expected):
    assert tree_busy(jobs, job, lambda item: item.get("port")) is expected


@pytest.mark.parametrize("extra, jobs, holds, warm, expected", [
    ({"port": "rust"}, [], {}, set(), True),
    ({}, [], {"dev": "swap"}, set(), False),
    ({"class": "full"}, [], {"dev": "swap"}, set(), True),
    ({"cost": None}, [], {}, set(), False),
    ({"cost": 0}, [], {}, set(), True),
    ({"warm_lock": "/wt/a/.warm"}, [], {}, {"/wt/a/.warm"}, False),
    ({}, [{"state": "running", "worktree": "/wt/a"}], {}, set(), False),
], ids=["free", "class-held", "other-class", "unpriced", "zero-cost", "warm-lock", "tree-busy"])
def test_startable(extra, jobs, holds, warm, expected):
    job = {"class": "dev", "cost": 1, "worktree": "/wt/a", **extra}
    assert startable(job, jobs, holds.get, lambda lock: lock in warm, lambda item: item.get("port")) is expected
