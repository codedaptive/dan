# codechi:test rit
from pathlib import Path
from types import SimpleNamespace

import pytest


V55_NOTE = (
    "\n\nOn a team that lands with ccdan land (branch flow v5.5, `docs/design/SPEC-branch-flow-v5.5.md`): "
    "`main` holds proven code and moves only when the landing script publishes a squash; "
    "`integration` is where one approved squash at a time is landed and tested by the combined integration tests. Each zone's "
    "work goes up as one squash, approved by Kong in approval review and landed by Nagatha; findings go back to the "
    "zone's coordinator. A publish is the last step; `validate-run` tests the tip of "
    "`main` and failures are fixed forward. Only the landing script moves `main` and "
    "`integration`; nobody commits on them."
)


@pytest.fixture
def team():
    return SimpleNamespace(m={"land": {"enabled": True, "v55": True, "landing": "landed-x"}, "seats": {"reviewer": "Kong", "lander": "Nagatha"}}, base="main", integration="integration", manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example")


@pytest.fixture
def module():
    from dan.runtime import roles_landing
    return roles_landing


def test_non_landing_team_has_no_note(module, team):
    team.m["land"]["enabled"] = False
    assert module.landing_note(team) == ""


@pytest.mark.parametrize("v55,fix_forward", [
    (True, False),
    (True, True),
    (False, False),
], ids=["send-back", "fix-forward", "v55-absent"])
def test_v55_landing_note(module, team, v55, fix_forward):
    if not v55:
        team.m["land"].pop("v55")
    if not fix_forward:
        assert module.landing_note(team) == V55_NOTE
        return
    team.m["review"] = "fix-forward"
    note = module.landing_note(team)
    assert "FIX-FORWARD" in note
    assert "findings go back" not in note
