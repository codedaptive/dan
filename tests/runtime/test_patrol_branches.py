from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def patrol_setup(runtime_codeteam, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "load_team", lambda t: {"lanes": {}})
    monkeypatch.setattr(runtime_codeteam, "registry_file", lambda t: Path("/fixture/registry"))
    monkeypatch.setattr(runtime_codeteam, "load_json", lambda path, default: default)
    monkeypatch.setattr(runtime_codeteam, "save_json", lambda path, value: None)
    monkeypatch.setattr(runtime_codeteam, "time", SimpleNamespace(time=lambda: 0))
    return SimpleNamespace(home=Path("/fixture"), general="general", orc_name=lambda: "orc")


def test_patrol_behind_only_has_nothing_to_act_on(runtime_codeteam, monkeypatch, patrol_setup, capsys):
    monkeypatch.setattr(runtime_codeteam, "branch_leftovers", lambda t, lanes: ([], [], [], 1, 1, 1, ["zone/x"]))
    runtime_codeteam.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=True))
    assert capsys.readouterr().out == "nothing to act on\n"


def test_patrol_stray_excludes_behind_from_branches(runtime_codeteam, monkeypatch, patrol_setup):
    posted = []
    monkeypatch.setattr(runtime_codeteam, "branch_leftovers", lambda t, lanes: (["stray"], [], [], 1, 0, 0, ["zone/x"]))
    monkeypatch.setattr(runtime_codeteam, "patrol_preamble", lambda t: "custom prefix: ")
    monkeypatch.setattr(runtime_codeteam, "post", lambda *args: posted.append(args))
    runtime_codeteam.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert len(posted) == 1
    assert posted[0][-1] == (
        "custom prefix: BRANCHES: 1 here and 0 on GitHub outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): stray"
    )
