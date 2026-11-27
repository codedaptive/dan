from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example")


@pytest.fixture
def module(load_session_module):
    return load_session_module("designer_landing", SimpleNamespace(
        landing=lambda t: True, land_v55=lambda t: True, landing_branch=lambda t: "landed-x"))


def test_designer_landing_v55_text(module, team):
    assert module.designer_landing(team) == (
        "\n\n## Committing (spec v5.5)\n\nYour documents land in zone `orc`, the orchestrator's: "
        "`codeteam-land /fixture/team.toml wo-cut orc <name> --paths <docs>` makes a request folder holding those paths plus the root files, conftest.py files and loaded test files they need. "
        "Generated files are not added at the cut; when the folder is widened (before a check or job submit in it), it also gains the generated files its changed inputs give, where the manifest's `[land.generated]` table lists them and its `orchestrator_owns` does not name them. "
        "If you change an input of a generated file, cut with no `--paths` instead; that whole-tree folder already holds every generated file, so run its generator there before you commit. "
        "Edit and commit in that folder (`jj commit`), then `codeteam-land /fixture/team.toml join <name>`. The orc zone's `zit`, `squash` and "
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
