# codechi:test zit
"""Request branch cleanup for ccwuji folders."""

import json

import pytest

from dan.runtime.api_resume.requests import _request_branch


@pytest.mark.parametrize("value,expected", [
    ("wo/z/item", "req/z/rwt-item"),
    ("agent-a123", "worktree-agent-a123"),
], ids=["ccwuji-folder", "agent-id"])
def test_request_branch(tmp_path, value, expected):
    w = str(tmp_path / value) if value.startswith("wo/") else value
    assert _request_branch(w) == expected


@pytest.mark.parametrize("state,deleted", [
    ("finished", True),
    ("live-folder", False),
    ("live-record", False),
    ("unpublished", False),
    ("published-other-zone", False),
])
def test_drop_request_branches(runtime_session, request_sweep, state, deleted):
    t, path, calls = request_sweep
    records = t.root / "land" / "wo"
    runtime_session.ports.files.ensure_folder(records)
    zone = "other" if state == "published-other-zone" else "z"
    if state != "unpublished":
        runtime_session.ports.files.write_text((records.parent / "v55-published.jsonl"), json.dumps({"zone": zone, "wos": ["item"]}) + "\n")
    if state == "live-folder":
        runtime_session.ports.files.ensure_folder(path)
    if state == "live-record":
        runtime_session.ports.files.write_text((records / "item.json"), '{}')

    result = runtime_session.drop_request_branches(t, [str(path)], "finished", False)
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
def test_sweep_closed_requests(runtime_session, request_sweep, monkeypatch, state, deleted):
    t, path, calls = request_sweep
    agent = t.root / "agents" / "agent-a123"
    if state in ("finished-worktree-entry", "mixed", "legacy"):
        worktrees = [] if state == "legacy" else [
            {"worktree": str(path), "branch": "refs/heads/req/z/rwt-item"},
        ]
        if state in ("mixed", "legacy"):
            worktrees.append({"worktree": str(agent), "branch": "refs/heads/worktree-agent-a123"})
            monkeypatch.setattr("dan.runtime.api_resume.requests._landed", lambda ports, repo, sha, tiers: True)
            monkeypatch.setattr(runtime_session, "_CWDS", [])
        monkeypatch.setattr("dan.runtime.api_resume.requests._worktrees", lambda ports, repo: worktrees)
    records = t.root / "land" / "wo"
    runtime_session.ports.files.ensure_folder(records)
    zone = "other" if state == "published-other-zone" else "z"
    if state != "unpublished":
        runtime_session.ports.files.write_text((records.parent / "v55-published.jsonl"), json.dumps({"zone": zone, "wos": ["item"]}) + "\n")
    if state == "live-folder":
        runtime_session.ports.files.ensure_folder(path)
    if state == "live-record":
        runtime_session.ports.files.write_text((records / "item.json"), '{}')
    ledger = t.lane_dir("z") / ".ledger-closed"
    runtime_session.ports.files.ensure_folder(ledger.parent)
    worktree_ids = "agent-a123" if state == "legacy" else str(path)
    if state == "mixed":
        worktree_ids += ",agent-a123"
    line = f"item · {worktree_ids} · 2026-12-09T12:00\n"
    runtime_session.ports.files.write_text(ledger, line)

    runtime_session.sweep_closed_requests(t, {"lanes": {"z": {}}}, False, None, [])
    pushes = [c[3:] for c in calls if c[3:4] == ["push"]]
    assert pushes == ([['push', '-q', 'origin', '--delete', 'refs/backup/req/z/rwt-item']]
                      if deleted and state != "legacy" else [])
    assert runtime_session.ports.files.read_text(ledger) == ("" if deleted else line)
    removes = [c[-1] for c in calls if c[3:5] == ["worktree", "remove"]]
    assert removes == ([str(agent)] if state in ("mixed", "legacy") else [])
    if state == "legacy":
        assert any(c[3:] == ["branch", "-D", "worktree-agent-a123"] for c in calls)
    assert not any(c[3:5] == ["branch", "-D"] and c[-1].startswith("req/") for c in calls)


def test_remove_wt(runtime_session, request_sweep):
    t, path, calls = request_sweep
    runtime_session.ports.files.ensure_folder(path)
    result = runtime_session._remove_wt(t, str(path), "finished", False, drop_branch=True, branch="req/z/rwt-n")
    assert result == 1
    assert not runtime_session.ports.files.exists(path)
    assert not any(c[3:5] == ["branch", "-D"] and c[-1].startswith("req/") for c in calls)
