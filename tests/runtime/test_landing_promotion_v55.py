# codechi:test rit
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", root=Path("/fixture/team"), manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example", designers=lambda: ["Designer"],
                           m={"land": {"v55": True}})


@pytest.fixture
def module(runtime_session, monkeypatch):
    monkeypatch.setattr(runtime_session, "TOOL_DIR", Path("/fixture/tools"))
    return runtime_session


# SPEC v5.5 §11 step 7: a manifest with no `[land] history` key means ccwuji.
@pytest.mark.parametrize("history", [pytest.param(None, id="absent"), pytest.param("ccwuji", id="ccwuji")])
def test_landing_promotion_v55_full_text(module, team, history):
    if history:
        team.m["land"]["history"] = history
    text = module.landing_promotion_v55(team)
    assert 'ccwuji save "<sentence>"' in text
    assert "jj commit" not in text
