import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example")


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "designer_landing", ROOT / "bin" / "land_v55" / "session" / "designer_landing.py"
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(landing=lambda t: True, land_v55=lambda t: True,
                                  landing_branch=lambda t: "landed-x")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


def test_designer_landing_v55_text(module, team):
    assert module.designer_landing(team) == (
        "\n\n## Committing (spec v5.5)\n\nYour documents land in zone `orc`, the orchestrator's: "
        "`codeteam-land /fixture/team.toml wo-cut orc <name> --paths <docs>` makes a request folder holding only those paths. Edit and "
        "commit in that folder (`jj commit`), then `codeteam-land /fixture/team.toml join <name>`. The orc zone's `zit`, `squash` and "
        "the message to Kong are Orc-Example's. Nobody commits on `main` or `integration` "
        "directly; the guard refuses it.\n"
    )


def test_designer_landing_v54_text(module, team):
    module.host.land_v55 = lambda t: False
    assert module.designer_landing(team) == (
        "\n\n## Committing (spec v5)\n\nYour documents land like any change: `codeteam-land /fixture/team.toml wo-cut orc <name>`, "
        "edit and commit in that tree, `codeteam-land /fixture/team.toml land <name>`. Nobody commits on `main` or "
        "`integration` directly; the guard refuses it.\n"
    )


def test_designer_landing_lab_names_only_its_base(module, team):
    # D461: a lab has one branch, so the Committing section names main alone.
    module.host.land_v55 = lambda t: False
    team.lab = True
    assert module.designer_landing(team) == (
        "\n\n## Committing (spec v5)\n\nYour documents land like any change: `codeteam-land /fixture/team.toml wo-cut orc <name>`, "
        "edit and commit in that tree, `codeteam-land /fixture/team.toml land <name>`. Nobody commits on `main` "
        "directly; the guard refuses it.\n"
    )


def test_designer_landing_v54_non_lab_names_base_and_integration(module, team):
    module.host.land_v55 = lambda t: False
    team.lab = False
    assert "Nobody commits on `main` or `integration` directly" in module.designer_landing(team)
