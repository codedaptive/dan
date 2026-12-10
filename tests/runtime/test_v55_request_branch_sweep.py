"""Request branch cleanup for ccwuji folders."""

import json
from types import SimpleNamespace

import pytest

from conftest import branch_team


@pytest.fixture
def request_sweep(runtime_codeteam, tmp_path, monkeypatch):
    t = branch_team({"land": {"enabled": True, "v55": True}}, tmp_path / "repo")
    t.root = tmp_path
    t.backup = True
    t.repo_name = "repo"
    t.lane_dir = lambda name: tmp_path / "workcrews" / name
    path = tmp_path / "wo" / "z" / "item"
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        args = argv[3:]
        stdout = ""
        rc = 0
        if args == ["ls-remote", "origin", "refs/backup/*"]:
            stdout = "abc\trefs/backup/req/z/rwt-item\n"
        elif args == ["log", "--format=%H", "--grep=^Request: item$", "-1"]:
            stdout = "abc\n"
        elif args and args[0] == "rev-parse":
            rc = 1
        elif args[:2] == ["worktree", "remove"] and path.exists():
            path.rmdir()
        return SimpleNamespace(returncode=rc, stdout=stdout, stderr="")

    monkeypatch.setattr(runtime_codeteam, "subprocess", SimpleNamespace(run=run))
    return t, path, calls


@pytest.mark.parametrize("value,expected", [
    ("wo/z/item", "req/z/rwt-item"),
    ("agent-a123", "worktree-agent-a123"),
], ids=["ccwuji-folder", "agent-id"])
def test_request_branch(runtime_codeteam, tmp_path, value, expected):
    w = str(tmp_path / value) if value.startswith("wo/") else value
    assert runtime_codeteam._request_branch(w) == expected


@pytest.mark.parametrize("state,deleted", [
    ("finished", True),
    ("live-folder", False),
    ("live-record", False),
    ("unpublished", False),
    ("published-other-zone", False),
])
def test_drop_request_branches(runtime_codeteam, request_sweep, state, deleted):
    t, path, calls = request_sweep
    records = t.root / "land" / "wo"
    records.mkdir(parents=True)
    zone = "other" if state == "published-other-zone" else "z"
    if state != "unpublished":
        (records.parent / "v55-published.jsonl").write_text(json.dumps({"zone": zone, "wos": ["item"]}) + "\n")
    if state == "live-folder":
        path.mkdir(parents=True)
    if state == "live-record":
        (records / "item.json").write_text('{}')

    result = runtime_codeteam.drop_request_branches(t, [str(path)], "finished", False)
    pushes = [c[3:] for c in calls if c[3:4] == ["push"]]
    assert pushes == ([['push', '-q', 'origin', '--delete', 'refs/backup/req/z/rwt-item']] if deleted else [])
    assert not any(c[3:5] == ["branch", "-D"] and c[-1].startswith("req/") for c in calls)
    assert result == int(deleted)


@pytest.mark.parametrize("state,deleted", [
    ("finished", True),
    ("finished-worktree-entry", True),
    ("mixed", True),
    ("legacy", True),
    ("live-folder", False),
    ("live-record", False),
    ("unpublished", False),
    ("published-other-zone", False),
])
def test_sweep_closed_requests(runtime_codeteam, request_sweep, monkeypatch, state, deleted):
    t, path, calls = request_sweep
    agent = t.root / "agents" / "agent-a123"
    if state in ("finished-worktree-entry", "mixed", "legacy"):
        worktrees = [] if state == "legacy" else [
            {"worktree": str(path), "branch": "refs/heads/req/z/rwt-item"},
        ]
        if state in ("mixed", "legacy"):
            worktrees.append({"worktree": str(agent), "branch": "refs/heads/worktree-agent-a123"})
            monkeypatch.setattr(runtime_codeteam, "_landed", lambda repo, sha, tiers: True)
            monkeypatch.setattr(runtime_codeteam, "_CWDS", [])
        monkeypatch.setattr(runtime_codeteam, "_worktrees", lambda repo: worktrees)
    records = t.root / "land" / "wo"
    records.mkdir(parents=True)
    zone = "other" if state == "published-other-zone" else "z"
    if state != "unpublished":
        (records.parent / "v55-published.jsonl").write_text(json.dumps({"zone": zone, "wos": ["item"]}) + "\n")
    if state == "live-folder":
        path.mkdir(parents=True)
    if state == "live-record":
        (records / "item.json").write_text('{}')
    ledger = t.lane_dir("z") / ".ledger-closed"
    ledger.parent.mkdir(parents=True)
    worktree_ids = "agent-a123" if state == "legacy" else str(path)
    if state == "mixed":
        worktree_ids += ",agent-a123"
    line = f"item · {worktree_ids} · 2026-12-09T12:00\n"
    ledger.write_text(line)

    runtime_codeteam.sweep_closed_requests(t, {"lanes": {"z": {}}}, False, None, [])
    pushes = [c[3:] for c in calls if c[3:4] == ["push"]]
    assert pushes == ([['push', '-q', 'origin', '--delete', 'refs/backup/req/z/rwt-item']]
                      if deleted and state != "legacy" else [])
    assert ledger.read_text() == ("" if deleted else line)
    removes = [c[-1] for c in calls if c[3:5] == ["worktree", "remove"]]
    assert removes == ([str(agent)] if state in ("mixed", "legacy") else [])
    if state == "legacy":
        assert any(c[3:] == ["branch", "-D", "worktree-agent-a123"] for c in calls)
    assert not any(c[3:5] == ["branch", "-D"] and c[-1].startswith("req/") for c in calls)


def test_remove_wt(runtime_codeteam, request_sweep):
    t, path, calls = request_sweep
    path.mkdir(parents=True)
    result = runtime_codeteam._remove_wt(t, str(path), "finished", False, drop_branch=True, branch="req/z/rwt-n")
    assert result == 1
    assert not path.exists()
    assert not any(c[3:5] == ["branch", "-D"] and c[-1].startswith("req/") for c in calls)
