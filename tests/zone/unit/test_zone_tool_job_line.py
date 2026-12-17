# codechi:test zut
import pytest
from dan.zone.job_line import job_line

LINE = "T1 dev done team-moot s1 /x cost=1 done exit 0"


@pytest.mark.parametrize("extra,expected", [
    ({"guarantee": "team"}, LINE + " guarantee=team"),
    ({}, LINE),
    ({"guarantee": ""}, LINE),
    ({"exit": -9, "exit_reason": "killed by SIGKILL"},
     "T1 dev done team-moot s1 /x cost=1 done exit -9 (killed by SIGKILL)"),
])
def test_job_line(zone_ports, extra, expected):
    job = {"ticket": "T1", "class": "dev", "state": "done", "team": "team-moot", "session": "s1",
           "worktree": "/x", "cost": 1, "exit": 0, **extra}
    assert job_line(job, ports=zone_ports) == expected
