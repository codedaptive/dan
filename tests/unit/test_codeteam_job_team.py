import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_job_team import job_team  # noqa: E402


def test_explicit_nonempty_team_takes_precedence():
    assert job_team({"team": "team-moot", "worktree": "/x/team-tessera/a"}) == "team-moot"


def test_empty_or_nonstring_team_falls_back_to_first_worktree_team():
    for team in ("", None, 42):
        assert job_team({"team": team, "worktree": "/x/team-tessera/team-moot/a"}) == "team-tessera"


def test_missing_team_falls_back_to_worktree():
    assert job_team({"worktree": "/x/team-moot/wo"}) == "team-moot"


def test_no_team_or_matching_worktree_returns_none():
    assert job_team({}) is None
    assert job_team({"worktree": "/x/not-team-moot/wo"}) is None
