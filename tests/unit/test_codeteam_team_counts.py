# codechi:test zut
import pytest

from dan.buildq.admission import team_counts


@pytest.mark.parametrize("jobs, expected", [
    ([{"team": "team-moot", "state": "running"}, {"team": "team-moot", "state": "queued", "hold": "warm"},
      {"team": "", "worktree": "/x/team-moot/wo", "state": "queued"},
      {"worktree": "/x/team-tessera/wo", "state": "running"}, {"state": "queued"},
      {"worktree": "/x/no-team/wo", "state": "running"}],
     {"moot": {"running": 1, "waiting": 2}, "tessera": {"running": 1, "waiting": 0}, "-": {"running": 1, "waiting": 1}}),
    ([{"team": "team-a", "state": "done"}, {"team": "team-b", "state": "broken"}], {}),
], ids=["running-waiting-fallback", "settled"])
def test_team_counts(jobs, expected):
    assert team_counts(jobs) == expected
