# codechi:test zit
"""Request branch cleanup for ccwuji folders."""

import json
from types import SimpleNamespace

import pytest

from dan.runtime.api_resume.requests import _request_branch


@pytest.mark.parametrize("value,expected", [
    ("wo/z/item", "req/z/rwt-item"),
    ("agent-a123", "worktree-agent-a123"),
], ids=["ccwuji-folder", "agent-id"])
def test_request_branch(tmp_path, value, expected):
    w = str(tmp_path / value) if value.startswith("wo/") else value
    assert _request_branch(w) == expected


@pytest.mark.parametrize("state,deleted,switched", [
    pytest.param("finished", True, False, id="finished"),
    pytest.param("finished", False, True, id="finished-switched"),
    pytest.param("live-folder", False, False, id="live-folder"),
    pytest.param("live-record", False, False, id="live-record"),
    pytest.param("unpublished", False, False, id="unpublished"),
    pytest.param("published-other-zone", False, False, id="published-other-zone"),
])
def test_drop_request_branches(runtime_session, request_sweep, state, deleted, switched):
    t, path, calls = request_sweep
    if switched:
        t.m["v2"] = {"save_push": True}
        runtime_session.ports.git.init(str(t.repo))
        runtime_session.ports.git.set_config(str(t.repo), "remote.origin.url", "https://host/o/r.git")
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
    assert pushes == ([['push', '-q', '/mirror', '--delete', 'refs/backup/req/z/rwt-item']] if deleted else [])
    assert not any(c[3:5] == ["branch", "-D"] and c[-1].startswith("req/") for c in calls)
    assert result == int(deleted)


@pytest.mark.parametrize("state,deleted,backup_push", [
    ("finished", True, True),
    ("finished-worktree-entry", True, True),
    ("mixed", False, True),
    ("legacy", False, False),
    ("live-folder", False, False),
    ("live-record", False, False),
    ("unpublished", False, False),
    ("published-other-zone", False, False),
])
def test_sweep_closed_requests(runtime_session, request_sweep, monkeypatch, capsys, state, deleted, backup_push):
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
    assert pushes == ([['push', '-q', '/mirror', '--delete', 'refs/backup/req/z/rwt-item']]
                      if backup_push else [])
    assert runtime_session.ports.files.read_text(ledger) == ("" if deleted else line)
    removes = [c[-1] for c in calls if c[3:5] == ["worktree", "remove"]]
    assert removes == []
    if state in ("mixed", "legacy"):
        assert not any(c[3:] == ["branch", "-D", "worktree-agent-a123"] for c in calls)
        assert "    left agent-a123 (agent worktree; the sweep never removes it)" in capsys.readouterr().out.splitlines()
    assert not any(c[3:5] == ["branch", "-D"] and c[-1].startswith("req/") for c in calls)


@pytest.mark.parametrize("switched", [
    pytest.param(False, id="unswitched-v2-up"),
    pytest.param(True, id="switched-v2-up"),
])
def test_cmd_sweep(runtime_session, cmd_sweep_team, capsys, switched):
    t, trees, calls = cmd_sweep_team
    if switched:
        t.m["v2"] = {"save_push": True}
        runtime_session.ports.git.init(str(t.repo))
        runtime_session.ports.git.set_config(str(t.repo), "remote.origin.url", "https://host/o/r.git")
    runtime_session.cmd_sweep(t, SimpleNamespace(dry_run=False))
    assert any(c[3:] == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]
               for c in calls) is switched
    assert [c[3:] for c in calls if c[3:5] == ["worktree", "remove"]] == [
        ["worktree", "remove", str(trees[1])],
    ]
    output = capsys.readouterr().out.splitlines()
    assert "  z: left agent-a123 (agent worktree)" in output
    assert "  z: swept item-b" in output


@pytest.mark.parametrize("agent,dry_run,expected", [
    (False, False, 1),
    (True, False, 0),
    (True, True, 0),
], ids=["ccwuji-folder", "agent-folder", "agent-folder-dry-run"])
def test_remove_wt(runtime_session, request_sweep, tmp_path, capsys, agent, dry_run, expected):
    t, path, calls = request_sweep
    if agent:
        path = tmp_path / ".claude" / "worktrees" / "agent-a123"
        path.mkdir(parents=True)
    runtime_session.ports.files.ensure_folder(path)
    branch = "worktree-agent-a123" if agent else "req/z/rwt-n"
    result = runtime_session._remove_wt(t, str(path), "finished", dry_run, drop_branch=True, branch=branch)
    assert result == expected
    assert runtime_session.ports.files.exists(path) is agent
    if agent:
        assert not any(c[3:5] in (["worktree", "remove"], ["branch", "-D"]) for c in calls)
        assert "    left agent-a123 (agent worktree; the sweep never removes it)" in capsys.readouterr().out.splitlines()
    assert not any(c[3:5] == ["branch", "-D"] and c[-1].startswith("req/") for c in calls)
