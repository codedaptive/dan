from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", root=Path("/fixture/team"), manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example", m={"land": {"v55": True}})


@pytest.fixture
def module(load_session_module, runtime_codeteam, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "TOOL_DIR", Path("/fixture/tools"))
    return load_session_module("designer_landing", runtime_codeteam)


# SPEC v5.5 §11 step 7: a manifest with no `[land] history` key means ccwuji.
@pytest.mark.parametrize("history", [pytest.param(None, id="absent"), pytest.param("ccwuji", id="ccwuji")])
def test_designer_landing_v55_text(module, team, history):
    if history:
        team.m["land"]["history"] = history
    text = module.designer_landing(team)
    assert 'ccwuji save "<sentence>"' in text
    assert "jj commit" not in text


def test_designer_landing_v54_text(module, team):
    team.m = {}
    assert module.designer_landing(team) == (
        "\n\n## Committing (spec v5)\n\nYour documents land like any change: `/fixture/tools/bin/codeteam-land /fixture/team.toml wo-cut orc <name>`, "
        "edit and commit in that tree, `/fixture/tools/bin/codeteam-land /fixture/team.toml land <name>`. Nobody commits on `main` or "
        "`integration` directly; the guard refuses it.\n"
    )


def test_designer_landing_lab_names_only_its_base(module, team):
    # D461: a lab has one branch, so the Committing section names main alone.
    team.m = {}
    team.lab = True
    assert module.designer_landing(team) == (
        "\n\n## Committing (spec v5)\n\nYour documents land like any change: `/fixture/tools/bin/codeteam-land /fixture/team.toml wo-cut orc <name>`, "
        "edit and commit in that tree, `/fixture/tools/bin/codeteam-land /fixture/team.toml land <name>`. Nobody commits on `main` "
        "directly; the guard refuses it.\n"
    )
