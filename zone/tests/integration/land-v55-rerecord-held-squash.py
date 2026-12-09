"""A waiting landing keeps its approved commit when its squash is re-recorded at a new commit with the same patch."""
import importlib
import itertools
import json
import os
from types import SimpleNamespace

import pytest

cl = importlib.import_module("land-v55-setup").load_entry("cl_rerecord_held_squash", run=None)
pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP") != "integration", reason="integration only")


@pytest.mark.parametrize("message", [pytest.param("same patch, new message", id="real-ccwuji")])
def test_approve_rerecords_waiting_member(ccwuji_sandbox, tmp_path, monkeypatch, message):
    cfg, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("app",), ("integration", "zone/app"), remote="origin.git")
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    manifest = tmp_path / "team.toml"
    manifest.write_text(f'repo = "{repo}"\nworktree_root = "{tmp_path / "team"}"\nbase = "main"\n'
                        '[[lanes]]\nname = "app"\npath = "app"\ntest = "true"\n'
                        '[land]\nv55 = true\nhistory = "ccwuji"\nseed_index = false\nnotify = "true"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    team = cl.Team(manifest, create=True)
    cl.ensure_ccwuji_repo(team, cfg)
    (team.root / "zwt").mkdir(parents=True, exist_ok=True)
    ccwuji(repo, "folder", "zone", "app", str(team.root / "zwt" / "app"), "--actor", "test")
    request = tmp_path / "request"
    ccwuji(repo, "folder", "request", "app", "first", str(request), "--paths", "app", "--actor", "test")
    (request / "app/file").write_text("first\n")
    ccwuji(request, "save", "first")
    ccwuji(request, "join")
    first = ccwuji(repo, "squash", "app", "--message=first", "--actor", "test")
    cl.save_approval(team, "app", first["commit"], "review", None)
    member = {"change_id": first["change_id"], "zone": "app", "commit": first["commit"]}
    (team.dir / cl.LANDING_FILE).write_text(json.dumps(member))

    moved = ccwuji(repo, "squash", "app", f"--message={message}", "--actor", "test")
    assert moved["change_id"] == first["change_id"]
    assert moved["commit"] != first["commit"]
    assert command(repo, "git", "diff", "--name-only", first["commit"], moved["commit"]) == ""
    assert cl.main([str(manifest), "approve", first["change_id"]]) in (None, 0)
    approval = cl.approval_record(team, "app")
    assert approval["commit_id"] == moved["commit"]
    assert approval["how"] == "re-record"
    assert cl.unapproved_members(team, member) == []


@pytest.mark.parametrize("saves, expected", [
    pytest.param([("A2", "re-record", "A")], [], id="moved-re-record"),
    pytest.param([("A2", "re-record", "A"), ("A3", "re-record", "A2")], [], id="moved-twice"),
    pytest.param([("A2", "re-record-fix", "A")],
                 [{"change_id": "X", "zone": "app", "commit": "A"}], id="moved-with-fix"),
    pytest.param([("B", "review", "A")],
                 [{"change_id": "X", "zone": "app", "commit": "A"}], id="reworked-reviewed"),
])
def test_unapproved_members_after_save(tmp_path, monkeypatch, saves, expected):
    team = SimpleNamespace(dir=tmp_path)
    member = {"change_id": "X", "zone": "app", "commit": "A"}
    (team.dir / cl.LANDING_FILE).write_text(json.dumps(member))
    times = itertools.count(1)
    monkeypatch.setattr(cl, "now", lambda: f"2026-12-02T00:00:{next(times):02d}+00:00")
    cl.save_approval(team, "app", "A", "review", None)
    for commit, how, previous in saves:
        cl.save_approval(team, "app", commit, how, previous)
    assert cl.unapproved_members(team, member) == expected


@pytest.mark.parametrize("commit, how, previous", [
    pytest.param("A2", "re-record", "A", id="published-after-move"),
])
def test_mark_approval_published_after_move(tmp_path, monkeypatch, commit, how, previous):
    team = SimpleNamespace(dir=tmp_path)
    member = {"change_id": "X", "zone": "app", "commit": "A"}
    (team.dir / cl.LANDING_FILE).write_text(json.dumps(member))
    times = itertools.count(1)
    monkeypatch.setattr(cl, "now", lambda: f"2026-12-02T00:00:{next(times):02d}+00:00")
    cl.save_approval(team, "app", "A", "review", None)
    cl.save_approval(team, "app", commit, how, previous)
    cl.mark_approval_published(team, "app", "A")
    assert cl.approval_record(team, "app") is None
