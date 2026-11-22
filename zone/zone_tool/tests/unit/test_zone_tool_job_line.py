import pytest

from zone_tool.job_line import job_line

LINE = "T1 dev done team-moot s1 /x cost=1 done exit 0"


@pytest.mark.parametrize("extra,expected", [
    ({"guarantee": "team"}, LINE + " guarantee=team"),
    ({}, LINE),
    ({"guarantee": ""}, LINE),
])
def test_job_line_appends_a_truthy_guarantee(extra, expected):
    job = {"ticket": "T1", "class": "dev", "state": "done", "team": "team-moot", "session": "s1",
           "worktree": "/x", "cost": 1, "exit": 0, **extra}
    assert job_line(job) == expected
