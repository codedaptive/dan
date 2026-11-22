import pytest

from codeteam_job_team import job_team


@pytest.mark.parametrize("job,expected", [
    pytest.param({"team": "team-moot", "worktree": "/x/team-tessera/a"}, "team-moot", id="explicit"),
    *[pytest.param({"team": team, "worktree": "/x/team-tessera/team-moot/a"}, "team-tessera", id=f"fallback-{team!r}")
      for team in ("", None, 42)],
    pytest.param({"worktree": "/x/team-moot/wo"}, "team-moot", id="missing-team"),
    pytest.param({}, None, id="empty"),
    pytest.param({"worktree": "/x/not-team-moot/wo"}, None, id="no-matching-team"),
])
def test_job_team(job, expected):
    assert job_team(job) == expected
