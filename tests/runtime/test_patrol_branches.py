# codechi:test zit
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from branch_cases import branch_team


@pytest.fixture
def patrol_setup(runtime_session, monkeypatch):
    monkeypatch.setattr(runtime_session, "load_team", lambda t: {"lanes": {}})
    monkeypatch.setattr(runtime_session, "registry_file", lambda t: Path("/fixture/registry"))
    monkeypatch.setattr(runtime_session, "load_json", lambda path, default: default)
    monkeypatch.setattr(runtime_session, "save_json", lambda path, value: None)
    return SimpleNamespace(home=Path("/fixture"), general="general", orc_name=lambda: "orc")


def test_patrol_stray_excludes_behind_from_branches(runtime_session, monkeypatch, patrol_setup):
    posted = []
    monkeypatch.setattr("dan.runtime.patrol.branch_leftovers", lambda session, t, lanes: (["stray"], [], [], 1, 0, 0, ["zone/x"]))
    monkeypatch.setattr(runtime_session, "patrol_preamble", lambda t: "custom prefix: ")
    monkeypatch.setattr(runtime_session, "post", lambda *args: posted.append(args))
    runtime_session.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert len(posted) == 1
    assert posted[0][-1] == (
        "custom prefix: BRANCHES: 1 here and 0 on GitHub outside the rule, 0 not mirrored "
        "(codeteam branch-audit lists them): stray"
    )


def test_patrol_sweep_due_has_no_branches(runtime_session, monkeypatch, patrol_setup, tmp_path, branch_git):
    runtime_session.ports.clock.sleep(datetime.fromisoformat("2026-12-10T10:00:00-06:00").timestamp())
    patrol_setup.__dict__.update(vars(branch_team({"land": {"enabled": True}}, tmp_path)))
    patrol_setup.root = tmp_path
    runtime_session.ports.files.ensure_folder((tmp_path / "land"))
    runtime_session.ports.files.write_text((tmp_path / "land" / "v55-published.jsonl"), json.dumps({
        "time": "2026-12-10T09:50:00-06:00", "zone": "z", "wos": ["item"],
    }) + "\n")
    branch_git("", "", "a refs/backup/req/z/rwt-item\n")
    posted = []
    monkeypatch.setattr(runtime_session, "patrol_preamble", lambda t: "")
    monkeypatch.setattr(runtime_session, "post", lambda *args: posted.append(args))
    runtime_session.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert not any("BRANCHES" in args[-1] for args in posted)
