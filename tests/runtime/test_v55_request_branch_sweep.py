# codechi:test zit
"""Request branch cleanup for ccwuji folders."""

import json

import pytest

from branch_cases import list_origin_heads
from dan.model.process import Result
from dan.runtime.api_resume.requests import _request_branch


@pytest.mark.parametrize("value,expected", [
    ("wo/z/item", "req/z/rwt-item"),
    ("agent-a123", "worktree-agent-a123"),
], ids=["ccwuji-folder", "agent-id"])
def test_request_branch(tmp_path, value, expected):
    w = str(tmp_path / value) if value.startswith("wo/") else value
    assert _request_branch(w) == expected


@pytest.mark.parametrize("fields,expected", [
    ("", True),
    ('mirror_remote = ""\n', True),
    ("local_only = true\n", False),
    ('local_only = true\nmirror_remote = "origin"\n', False),
    ("backup = false\n", True),
], ids=["default", "mirror-key-unread", "local-only", "local-only-named-mirror", "backup-key-unread"])
def test_team_origin_cleanup(runtime_session, shared_files, tmp_path, fields, expected):
    manifest = tmp_path / "demo.toml"
    shared_files.write_text(manifest, 'product = "demo"\nrepo = "~/repo"\nbase = "main"\n' + fields)
    assert runtime_session.Team(manifest).origin_cleanup is expected


@pytest.mark.parametrize("origin_cleanup,origin_calls", [
    (True, [["remote", "get-url", "origin"], ["ls-remote", "--heads", "origin"],
            ["push", "-q", "origin", "--delete", "worktree-agent-a123"]]),
    (False, []),
], ids=["origin-cleanup", "local-only"])
def test_drop_request_branches(runtime_session, request_sweep, origin_cleanup, origin_calls):
    t, path, calls = request_sweep
    t.origin_cleanup = origin_cleanup
    programs = runtime_session.ports.proc.programs
    answer = programs["git"]
    programs["git"] = lambda request: (0, Result(0)) if request.argv[3] == "rev-parse" else answer(request)
    list_origin_heads(programs, "worktree-agent-a123", "req/z/rwt-item")

    result = runtime_session.drop_request_branches(t, [str(path), "agent-a123"], "finished", False)
    assert [c[-1] for c in calls if c[3:5] == ["branch", "-D"]] == ["worktree-agent-a123"]
    assert [c[3:] for c in calls if "origin" in c] == origin_calls
    assert not any("refs/backup" in arg for c in calls for arg in c)
    assert result == 1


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
    t.origin_cleanup = True
    list_origin_heads(runtime_session.ports.proc.programs, "worktree-agent-a123", "req/z/rwt-item")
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
    assert [c[3:] for c in calls if c[3] == "push"] == (
        [["push", "-q", "origin", "--delete", "worktree-agent-a123"]] if state in ("mixed", "legacy") else [])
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
