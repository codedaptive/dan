import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
V54 = (
    "PATROL: act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane its next queued request "
    "(sleep it first if it predates current settings). DEAD LEAD: tell the lane its lead is gone and to start a new "
    "one from the lead's worktree and the order. SERIAL: tell the lane which queued requests touch different "
    "files and can run as parallel leads. BRANCHES: find whose they are; finished work's branches go "
    "(here and on GitHub), live work's get pushed. Lines: "
)
V55 = (
    "PATROL: act on each line. IDLE WITH WORK or ASLEEP WITH WORK: send that lane its next queued request "
    "(sleep it first if it predates current settings). DEAD LEAD: tell the lane its lead is gone and to start a new "
    "one from the lead's worktree and the order. SERIAL: tell the lane which queued requests touch different "
    "files and can run as parallel leads. BRANCHES: find whose they are; finished work's branches go "
    "(here and on GitHub); live work's are copied to refs/backup/* on GitHub, never pushed to its branches. Lines: "
)


@pytest.fixture
def module(monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "patrol_preamble", ROOT / "bin" / "land_v55" / "session" / "patrol_preamble.py"
    )
    module = importlib.util.module_from_spec(spec)
    module.host = SimpleNamespace(land_v55=lambda t: False)
    monkeypatch.setattr(sys, "dont_write_bytecode", True)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


def test_patrol_preamble_v54_exact(module):
    assert module.patrol_preamble(object()) == V54


def test_patrol_preamble_v55_exact(module):
    module.host.land_v55 = lambda t: True
    result = module.patrol_preamble(object())
    assert result == V55
    assert "get pushed" not in result


def test_patrol_preamble_passes_team_to_host(module):
    calls = []
    team = object()
    module.host.land_v55 = lambda t: calls.append(t) or False
    module.patrol_preamble(team)
    assert len(calls) == 1
    assert calls[0] is team


def test_patrol_preamble_bound_into_codeteam(codeteam):
    assert codeteam.patrol_preamble(SimpleNamespace(m={"land": {"v55": True}})) == V55
    assert codeteam.patrol_preamble(SimpleNamespace(m={})) == V54


def test_patrol_preamble_used_in_post(codeteam, monkeypatch):
    team = SimpleNamespace(home=Path("/fixture"), general="general", orc_name=lambda: "orc")
    posted = []
    monkeypatch.setattr(codeteam, "load_team", lambda t: {"lanes": {}})
    monkeypatch.setattr(codeteam, "registry_file", lambda t: Path("/fixture/registry"))
    monkeypatch.setattr(codeteam, "load_json", lambda path, default: default)
    monkeypatch.setattr(codeteam, "save_json", lambda path, value: None)
    monkeypatch.setattr(codeteam, "branch_leftovers", lambda t, lanes: (["stray"], [], [], 1, 0, 0))
    monkeypatch.setattr(codeteam, "patrol_preamble", lambda t: "custom prefix: ", raising=False)
    monkeypatch.setattr(codeteam, "post", lambda *args: posted.append(args))
    codeteam.cmd_patrol(team, SimpleNamespace(dry_run=False))
    assert len(posted) == 1
    assert posted[0][-1] == (
        "custom prefix: BRANCHES: 1 here and 0 on GitHub outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): stray"
    )
