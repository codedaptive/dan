# codechi:test rit
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def team():
    return SimpleNamespace(m={"land": {"enabled": True, "landing": "landed-x"}}, base="main", integration="integration", manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example")


@pytest.fixture
def module():
    from dan.runtime import roles_landing
    return roles_landing


@pytest.mark.parametrize("lab", [pytest.param(False, id="team"), pytest.param(True, id="lab")])
@pytest.mark.parametrize("review", [pytest.param("send-back", id="send-back"), pytest.param("fix-forward", id="fix-forward")])
def test_v55_landing_note(module, team, review, lab):
    team.lab = lab
    team.m["review"] = review
    note = module.landing_note(team)
    assert all(token in note for token in ("v5.5", "`main`", "`integration`", "`validate-run`"))
    assert "v5.4" not in note and "landed-x" not in note
    assert ("FIX-FORWARD" in note) == (review == "fix-forward")


def test_non_landing_team_has_no_note(module, team):
    team.m["land"]["enabled"] = False
    assert module.landing_note(team) == ""
