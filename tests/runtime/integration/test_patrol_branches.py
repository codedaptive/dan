# codechi:test zit
import json
from datetime import datetime
from pathlib import Path
from types import SimpleNamespace

import pytest

from branch_cases import branch_team
import dan.runtime.patrol as patrol_module


@pytest.fixture
def patrol_setup(runtime_session, monkeypatch):
    monkeypatch.setattr(runtime_session, "load_team", lambda t: {"lanes": {}})
    monkeypatch.setattr(runtime_session, "registry_file", lambda t: Path("/fixture/registry"))
    monkeypatch.setattr(runtime_session, "load_json", lambda path, default: default)
    monkeypatch.setattr(runtime_session, "save_json", lambda path, value: None)
    monkeypatch.setattr(patrol_module, "mirror_on", lambda manifest, save_push=False: False)
    monkeypatch.setattr(patrol_module, "save_push_switched", lambda git, repo, manifest: False, raising=False)
    return SimpleNamespace(home=Path("/fixture"), general="general", orc_name=lambda: "orc",
                           heads_remote=None, mirror_remote=None, prefix="lane/", integration="integration",
                           m={}, repo=Path("/fixture/repo"))


@pytest.mark.parametrize("heads_remote,expected", [
    pytest.param(None, "custom prefix: BRANCHES: 1 here and 0 on origin outside the rule, 0 not mirrored "
                 "(codeteam branch-audit lists them): stray", id="default"),
    pytest.param("none", "custom prefix: BRANCHES: 1 here outside the rule, 0 not mirrored "
                 "(codeteam branch-audit lists them): stray", id="off"),
    pytest.param("https://user:tok@example.com/r.git",
                 "custom prefix: BRANCHES: 1 here and 0 on https://example.com/r.git outside the rule, "
                 "0 not mirrored (codeteam branch-audit lists them): stray", id="url"),
])
def test_patrol_stray_excludes_behind_from_branches(runtime_session, monkeypatch, patrol_setup, heads_remote, expected):
    posted = []
    patrol_setup.heads_remote = heads_remote
    monkeypatch.setattr("dan.runtime.patrol.branch_leftovers", lambda session, t, lanes: (["stray"], [], [], 1, 0, 0, ["zone/x"]))
    monkeypatch.setattr(runtime_session, "patrol_preamble", lambda heads_remote, mirror_on=False: "custom prefix: ")
    monkeypatch.setattr(runtime_session, "post", lambda *args: posted.append(args))
    runtime_session.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert len(posted) == 1
    assert posted[0][-1] == expected


@pytest.mark.parametrize("save_push,reader_result,expected_save_push,expected_mirror", [
    pytest.param(False, True, False, True, id="mirror"),
    pytest.param(True, False, True, False, id="save-push"),
])
def test_patrol_post_mirror_wiring(runtime_session, monkeypatch, patrol_setup,
                                   save_push, reader_result, expected_save_push, expected_mirror):
    switched_calls = []
    reader_calls = []
    preamble_calls = []
    posted = []
    patrol_setup.heads_remote = "gh"

    def switched(git, repo, manifest):
        switched_calls.append((git, repo, manifest))
        return save_push

    def reader(manifest, save_push=False):
        reader_calls.append((manifest, save_push))
        return reader_result

    def preamble(heads_remote, mirror_on=None):
        preamble_calls.append((heads_remote, mirror_on))
        return "custom prefix: "

    monkeypatch.setattr(patrol_module, "save_push_switched", switched)
    monkeypatch.setattr(patrol_module, "mirror_on", reader)
    monkeypatch.setattr("dan.runtime.patrol.branch_leftovers", lambda session, t, lanes: (["stray"], [], [], 1, 0, 0, ["zone/x"]))
    monkeypatch.setattr(runtime_session, "patrol_preamble", preamble)
    monkeypatch.setattr(runtime_session, "post", lambda *args: posted.append(args))
    runtime_session.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert len(posted) == 1
    assert posted[0][-1].startswith("custom prefix: BRANCHES:")
    assert switched_calls == [(runtime_session.ports.git, "/fixture/repo", patrol_setup.m)]
    assert reader_calls == [(patrol_setup.m, expected_save_push)]
    assert preamble_calls == [("gh", expected_mirror)]


@pytest.mark.parametrize("error", [
    pytest.param("git ls-remote --heads https://user:s3cr3t@host/o/r.git: fatal: unable to access "
                 "'https://user:s3cr3t@host/o/r.git/'", id="credentials"),
])
def test_patrol_branch_error_scrubs_credentials(runtime_session, monkeypatch, patrol_setup, capsys, error):
    def fail(session, t, lanes):
        raise RuntimeError(error)

    monkeypatch.setattr("dan.runtime.patrol.branch_leftovers", fail)
    runtime_session.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=True))
    assert capsys.readouterr().out.splitlines() == [
        "  patrol: branch audit skipped (RuntimeError: git ls-remote --heads https://host/o/r.git: "
        "fatal: unable to access 'https://host/o/r.git/')",
        "nothing to act on",
    ]


def test_patrol_branch_error_with_clean_remote(runtime_session, monkeypatch, patrol_setup, capsys):
    def fail(session, t, lanes):
        raise RuntimeError("git ls-remote --heads https://host/o/r.git: fatal: unable to access "
                           "'https://user:s3cr3t@host/o/r.git/': denied")

    monkeypatch.setattr("dan.runtime.patrol.branch_leftovers", fail)
    runtime_session.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=True))
    assert capsys.readouterr().out.splitlines() == [
        "  patrol: branch audit skipped (RuntimeError: git ls-remote --heads https://host/o/r.git: fatal: unable to access 'https://host/o/r.git/': denied)",
        "nothing to act on",
    ]


def test_patrol_sweep_due_has_no_branches(runtime_session, monkeypatch, patrol_setup, tmp_path, branch_git):
    runtime_session.ports.clock.sleep(datetime.fromisoformat("2026-12-10T10:00:00-06:00").timestamp())
    patrol_setup.__dict__.update(vars(branch_team({"land": {"v55": True}}, tmp_path)))
    patrol_setup.root = tmp_path
    runtime_session.ports.files.ensure_folder((tmp_path / "land"))
    runtime_session.ports.files.write_text((tmp_path / "land" / "v55-published.jsonl"), json.dumps({
        "time": "2026-12-10T09:50:00-06:00", "zone": "z", "wos": ["item"],
    }) + "\n")
    branch_git("", "", "a refs/backup/req/z/rwt-item\n")
    posted = []
    monkeypatch.setattr(runtime_session, "patrol_preamble", lambda heads_remote, mirror_on=False: "")
    monkeypatch.setattr(runtime_session, "post", lambda *args: posted.append(args))
    runtime_session.cmd_patrol(patrol_setup, SimpleNamespace(dry_run=False))
    assert not any("BRANCHES" in args[-1] for args in posted)
