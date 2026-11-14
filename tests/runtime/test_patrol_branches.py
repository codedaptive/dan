import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in (
            "CT_COMPACT_HOURS",
            "CT_EXIT_HOURS",
            "CT_SWAP_IDLE_MIN",
            "CT_API_RESUME_PER_RUN",
        ):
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


@pytest.fixture
def patrol_setup(codeteam, monkeypatch):
    monkeypatch.setattr(codeteam, "load_team", lambda t: {"lanes": {}})
    monkeypatch.setattr(codeteam, "registry_file", lambda t: Path("/fixture/registry"))
    monkeypatch.setattr(codeteam, "load_json", lambda path, default: default)
    monkeypatch.setattr(codeteam, "save_json", lambda path, value: None)
    monkeypatch.setattr(codeteam, "time", SimpleNamespace(time=lambda: 0))
    return SimpleNamespace(home=Path("/fixture"), general="general", orc_name=lambda: "orc")


def test_patrol_behind_only_has_nothing_to_act_on(codeteam, monkeypatch, patrol_setup, capsys):
    monkeypatch.setattr(codeteam, "branch_leftovers", lambda t, lanes: ([], [], [], 1, 1, 1, ["zone/x"]))
    codeteam.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=True))
    assert capsys.readouterr().out == "nothing to act on\n"


def test_patrol_stray_excludes_behind_from_branches(codeteam, monkeypatch, patrol_setup):
    posted = []
    monkeypatch.setattr(codeteam, "branch_leftovers", lambda t, lanes: (["stray"], [], [], 1, 0, 0, ["zone/x"]))
    monkeypatch.setattr(codeteam, "patrol_preamble", lambda t: "custom prefix: ")
    monkeypatch.setattr(codeteam, "post", lambda *args: posted.append(args))
    codeteam.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert len(posted) == 1
    assert posted[0][-1] == (
        "custom prefix: BRANCHES: 1 here and 0 on GitHub outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): stray"
    )
