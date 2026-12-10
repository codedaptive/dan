import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from conftest import branch_team


@pytest.fixture
def patrol_setup(runtime_codeteam, monkeypatch):
    monkeypatch.setattr(runtime_codeteam, "load_team", lambda t: {"lanes": {}})
    monkeypatch.setattr(runtime_codeteam, "registry_file", lambda t: Path("/fixture/registry"))
    monkeypatch.setattr(runtime_codeteam, "load_json", lambda path, default: default)
    monkeypatch.setattr(runtime_codeteam, "save_json", lambda path, value: None)
    monkeypatch.setattr(runtime_codeteam, "time", SimpleNamespace(time=lambda: 0))
    return SimpleNamespace(home=Path("/fixture"), general="general", orc_name=lambda: "orc")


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


def test_patrol_sweep_due_has_no_branches(runtime_codeteam, monkeypatch, patrol_setup, tmp_path, branch_git):
    class FixedDateTime(datetime):
        @classmethod
        def now(cls, tz=None):
            fixed = cls.fromisoformat("2026-12-10T10:00:00-06:00")
            return fixed.astimezone(tz) if tz is not None else fixed

    monkeypatch.setattr(runtime_codeteam, "datetime", FixedDateTime)
    patrol_setup.__dict__.update(vars(branch_team({"land": {"v55": True}}, tmp_path)))
    patrol_setup.root = tmp_path
    (tmp_path / "land").mkdir()
    (tmp_path / "land" / "v55-published.jsonl").write_text(json.dumps({
        "time": "2026-12-10T09:50:00-06:00", "zone": "z", "wos": ["item"],
    }) + "\n")
    branch_git("", "", "a refs/backup/req/z/rwt-item\n")
    posted = []
    monkeypatch.setattr(runtime_codeteam, "patrol_preamble", lambda t: "")
    monkeypatch.setattr(runtime_codeteam, "post", lambda *args: posted.append(args))
    runtime_codeteam.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert not any("BRANCHES" in args[-1] for args in posted)
