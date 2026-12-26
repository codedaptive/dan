# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

import pytest


@pytest.fixture
def patrol_setup(runtime_session, monkeypatch):
    monkeypatch.setattr(runtime_session, "load_team", lambda t: {"lanes": {}})
    monkeypatch.setattr(runtime_session, "registry_file", lambda t: Path("/fixture/registry"))
    monkeypatch.setattr(runtime_session, "load_json", lambda path, default: default)
    monkeypatch.setattr(runtime_session, "save_json", lambda path, value: None)
    return SimpleNamespace(home=Path("/fixture"), general="general", orc_name=lambda: "orc")


@pytest.mark.parametrize("leftovers,line", [
    ((["stray"], [], [], 1, 0, 0, ""),
     "BRANCHES: 1 here and 0 on GitHub outside the rule, 0 not mirrored (codeteam branch-audit lists them): stray"),
    (([], [], [], 1, 0, 0, "zone copies not checked"), "BRANCHES: zone copies not checked"),
], ids=["stray", "zone-note"])
def test_patrol_posts_branches_line(runtime_session, monkeypatch, patrol_setup, leftovers, line):
    posted = []
    monkeypatch.setattr("dan.runtime.patrol.branch_leftovers", lambda session, t, lanes: leftovers)
    monkeypatch.setattr(runtime_session, "patrol_preamble", lambda t: "custom prefix: ")
    monkeypatch.setattr(runtime_session, "post", lambda *args: posted.append(args))
    runtime_session.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert [args[-1] for args in posted] == [f"custom prefix: {line}"]
