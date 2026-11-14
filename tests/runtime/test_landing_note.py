import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
V55_NOTE = (
    "\n\nOn a team that lands with codeteam-land (branch flow v5.5, `docs/design/SPEC-branch-flow-v5.5.md`): "
    "`main` holds proven code and moves only when the landing script publishes a squash (G8); "
    "`integration` is where one approved squash at a time is landed and tested (G6-G7). Each zone's "
    "work goes up as one squash, approved by Kong (G5) and landed by Nagatha; findings go back to the "
    "zone's coordinator. A publish is the last step; `validate-run` tests the tip of "
    "`main` and failures are fixed forward. Only the landing script moves `main` and "
    "`integration`; nobody commits on them."
)
V54_NOTE = (
    "\n\nOn a team that lands with codeteam-land (branch flow v5.4, `docs/design/SPEC-branch-flow-v5.4.md`): "
    "`main` holds proven code and moves only at Stage 7, by fast-forward; "
    "`integration` is a copy of `main`, fast-forwarded right after it moves, and every work order "
    "tree is cut from it; `landed-x` holds work that has landed and is not yet proven, and moves "
    "only at Stage 4. Kong reviews each work order before it lands (Stage 3) and sends findings back to "
    "its zone's coordinator. Stage 7 promotes on test results only and tells only the coordinators whose "
    "open work orders the promote reaches. Only the landing tool moves the three; nobody commits on them "
    "directly."
)


@pytest.fixture
def team():
    return SimpleNamespace(base="main", integration="integration", manifest=Path("/fixture/team.toml"),
                           orc_name=lambda: "Orc-Example")


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location("landing_note", ROOT / "bin" / "land_v55" / "session" / "landing_note.py")
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(landing=lambda t: True, land_v55=lambda t: True,
                                  landing_branch=lambda t: "landed-x")
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


def test_non_landing_team_has_no_note(module, team):
    module.host.landing = lambda t: False
    assert module.landing_note(team) == ""


def test_v55_landing_note(module, team):
    assert module.landing_note(team) == V55_NOTE


def test_v54_landing_note(module, team):
    module.host.land_v55 = lambda t: False
    assert module.landing_note(team) == V54_NOTE


def test_landing_note_reads_host_at_call_time(module, team):
    assert module.landing_note(team) == V55_NOTE
    module.host.land_v55 = lambda t: False
    assert module.landing_note(team) == V54_NOTE
