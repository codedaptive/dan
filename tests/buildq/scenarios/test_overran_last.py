# codechi:test zut
import pytest

from dan.buildq.runner.overran_last import overran_last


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
