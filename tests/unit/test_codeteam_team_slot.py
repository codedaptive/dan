# codechi:test zut
import pytest

from dan.buildq.admission import busy_teams, team_slot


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


@pytest.mark.parametrize("jobs, expected", [
    pytest.param([], {None}, id="empty"),
    pytest.param([job("team-a", state="running"), job("team-b"), job("team-c", state="done")], {"team-a", None},
                 id="running-only"),
    pytest.param([job("team-a", state="running", guarantee="quick"),
                  {"worktree": "/x/team-b/wo", "class": "full", "state": "running", "guarantee": "long"}],
                 {"team-a", "team-b", None}, id="quick-long-hold"),
    pytest.param([job(None, state="running")], {None}, id="no-team"),
])
def test_busy_teams(jobs, expected):
    assert busy_teams(jobs) == expected
