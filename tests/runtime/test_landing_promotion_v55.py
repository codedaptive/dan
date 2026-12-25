# codechi:test rit
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", root=Path("/fixture/team"), manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example", designers=lambda: ["Designer"],
                           m={"land": {"enabled": True}})


@pytest.fixture
def module(runtime_session, monkeypatch):
    monkeypatch.setattr(runtime_session, "TOOL_DIR", Path("/fixture/tools"))
    return runtime_session


@pytest.mark.parametrize("history", [pytest.param(None, id="absent"), pytest.param("ccwuji", id="ccwuji")])
def test_landing_promotion_v55_full_text(module, team, history):
    if history:
        team.m["land"]["history"] = history
    text = module.landing_promotion(team)
    assert 'ccwuji save "<sentence>"' in text
    assert "jj commit" not in text
