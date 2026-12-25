# codechi:test rit
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", root=Path("/fixture/team"), manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example", m={"land": {"enabled": True}})


@pytest.fixture
def module(runtime_session, monkeypatch):
    monkeypatch.setattr(runtime_session, "TOOL_DIR", Path("/fixture/tools"))
    return runtime_session


@pytest.mark.parametrize("history", [pytest.param(None, id="absent"), pytest.param("ccwuji", id="ccwuji")])
@pytest.mark.parametrize("lab", [pytest.param(False, id="team"), pytest.param(True, id="lab")])
def test_designer_landing_v55_text(module, team, history, lab):
    team.lab = lab
    if history:
        team.m["land"]["history"] = history
    text = module.designer_landing(team)
    assert 'ccwuji save "<sentence>"' in text
    assert "join <name>" in text and "squash" in text
    assert "jj commit" not in text and "land <name>" not in text
