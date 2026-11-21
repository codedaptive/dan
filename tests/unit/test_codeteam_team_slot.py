import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_team_slot import team_slot  # noqa: E402


CLASSES = ("land", "full", "post", "pre", "dev")


def job(team, cls="dev", submitted=1, state="queued", **extra):
    return {"team": team, "class": cls, "submitted": submitted, "state": state, **extra}


@pytest.mark.parametrize("jobs, expected", [
    ([job("team-a"), job("team-a", "full", state="running", kind="slot")], None),
    ([job("team-a", "dev", 1), job("team-a", "post", 10)], job("team-a", "post", 10)),
    ([job("team-a", "dev", 9), job("team-a", "dev", 3), job("team-a", "dev", 1, held=True)], job("team-a", "dev", 3)),
    ([job("team-a", "dev", 1), job("team-a", "post", 9), job("team-b", "dev", 5)], job("team-b", "dev", 5)),
    ([job("team-a", submitted=1, held=True), job("team-b", submitted=2)], job("team-b", submitted=2)),
    ([job(None)], None),
    ([{"worktree": "/x/team-a/wo", "class": "dev", "submitted": 1, "state": "queued"}],
     {"worktree": "/x/team-a/wo", "class": "dev", "submitted": 1, "state": "queued"}),
    ([job("team-a", state="done"), job("team-a", state="broken"), job("team-b", state="done"), job("team-a", submitted=5)], job("team-a", submitted=5)),
    ([job("team-a", state="done"), job("team-a", state="broken"), job("team-b", state="done")], None),
    ([job("team-a", "other")], None),
], ids=["running-slot", "class-order", "oldest-startable", "earliest-team-choice", "held-team",
        "no-team", "worktree-team", "done-broken-with-waiting", "done-broken-only", "unknown-class"])
def test_team_slot(jobs, expected):
    assert team_slot(jobs, CLASSES, lambda j: not j.get("held")) == expected
