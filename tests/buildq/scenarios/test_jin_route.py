# codechi:test zut
import pytest

from dan.buildq.runner.jin_route import jin_route
from dan.buildq.runner.overran_last import overran_last


@pytest.mark.parametrize("estimate, overran, cutoff, team_free, pool_free, expected", [
    pytest.param(3.2, False, 5, True, True, ("pool", "estimate 3.2 min under cutoff"), id="under-takes-pool"),
    pytest.param(12.0, False, 5, True, True, ("team", "estimate 12 min over cutoff"), id="over-takes-team"),
    pytest.param(None, False, 5, True, True, ("team", "no stored time"), id="no-time-takes-team"),
    pytest.param(3.2, True, 5, True, True, ("team", "overran last time"), id="overran-takes-team"),
    pytest.param(12.0, False, 5, False, True, (None, "team slot busy"), id="over-busy-waits"),
    pytest.param(5.0, False, 5, True, True, ("team", "estimate 5 min over cutoff"), id="at-cutoff-is-over"),
    pytest.param(0.75, False, 5, True, False, ("team", "estimate 0.75 min under cutoff"), id="under-pool-busy-takes-team"),
    pytest.param(3.2, False, 5, False, False, (None, "pool and team slot busy"), id="under-both-busy-waits"),
    pytest.param(None, False, 5, False, True, (None, "team slot busy"), id="no-time-team-busy-waits"),
])
def test_jin_route(estimate, overran, cutoff, team_free, pool_free, expected):
    assert jin_route(estimate, overran, cutoff, team_free, pool_free) == expected


JOB = {
    "ticket": "current",
    "kind": "slot",
    "tool": "ccjin",
    "state": "running",
    "team": "alpha",
    "worktree": "/work/team-alpha/tree",
    "command": ["ccjin", "prove", "--level", "zut"],
    "started": 1000,
    "finished": None,
}
PREVIOUS = JOB | {"ticket": "old", "state": "done", "started": 100, "finished": 500}


@pytest.mark.parametrize("jobs, expected", [
    pytest.param([], False, id="no-earlier-run"),
    pytest.param([PREVIOUS], True, id="last-long"),
    pytest.param([PREVIOUS | {"finished": 300}], False, id="last-short"),
    pytest.param([PREVIOUS, PREVIOUS | {"ticket": "new", "started": 600, "finished": 800}],
                 False, id="newest-short-decides"),
    pytest.param([PREVIOUS | {"team": "beta"}], False, id="other-team"),
    pytest.param([PREVIOUS | {"worktree": "/work/team-alpha/other"}], False, id="other-worktree"),
    pytest.param([PREVIOUS | {"command": ["ccjin", "prove", "--level", "zit"]}],
                 False, id="other-command"),
    pytest.param([PREVIOUS | {"state": "running"}], False, id="running-not-settled"),
])
def test_overran_last(jobs, expected):
    assert overran_last(jobs, JOB, 5) is expected
