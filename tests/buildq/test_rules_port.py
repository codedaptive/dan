# codechi:test zut
from collections import Counter

import pytest

from dan.buildq.rules import queue_rules


@pytest.fixture(params=["production", "runner-fixture"])
def rules_provider(request):
    if request.param == "production":
        return queue_rules()
    return request.getfixturevalue("ports").rules


@pytest.mark.parametrize("jobs,expected", [
    pytest.param([], (Counter(), 0.0), id="empty"),
    pytest.param([
        {"state": "running", "class": "dev", "cost": 1.5},
        {"state": "running", "class": "dev", "cost": 2.0},
        {"state": "running", "class": "post", "cost": 0.5},
    ], (Counter({"dev": 2, "post": 1}), 4.0), id="running-per-class"),
    pytest.param([
        {"state": "running", "class": "dev", "guarantee": "quick", "cost": 8},
        {"state": "running", "class": "post", "guarantee": "long", "cost": 9},
        {"state": "running", "class": "dev", "guarantee": "team", "cost": 2},
    ], (Counter({"dev": 1}), 2.0), id="exclude-quick-and-long"),
    pytest.param([
        {"state": "queued", "class": "dev", "cost": 10},
        {"state": "done", "class": "post", "cost": 10},
        {"state": "running", "class": "post", "cost": None},
        {"state": "running", "class": "post", "cost": 1.5},
    ], (Counter({"post": 2}), 1.5), id="running-only-and-null-cost"),
])
def test_pool_totals(rules_provider, jobs, expected):
    assert rules_provider.pool_totals(jobs) == expected


@pytest.mark.parametrize("jobs,expected", [
    pytest.param([], {None}, id="empty"),
    pytest.param([
        {"state": "running", "team": "alpha"},
        {"state": "running", "team": "beta"},
        {"state": "running", "team": "alpha"},
    ], {None, "alpha", "beta"}, id="running-teams"),
    pytest.param([
        {"state": "running", "worktree": "/scratch/team-cedar/wo/build"},
        {"state": "running", "team": "named", "worktree": "/scratch/team-other/wo"},
        {"state": "running", "worktree": "/scratch/no-team/wo"},
    ], {None, "team-cedar", "named"}, id="worktree-and-explicit-team"),
    pytest.param([
        {"state": "queued", "team": "waiting"},
        {"state": "done", "team": "finished"},
        {"state": "running", "team": "active", "guarantee": "quick"},
        {"state": "running", "team": "long-runner", "guarantee": "long"},
    ], {None, "active", "long-runner"}, id="running-only-all-lanes"),
])
def test_busy_teams(rules_provider, jobs, expected):
    assert rules_provider.busy_teams(jobs) == expected
