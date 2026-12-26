# codechi:test zit
"""Paired Bash events use a linked Git checkout, receipt store, and clock in memory."""
import json
import stat

import pytest


@pytest.mark.parametrize("case", [
    pytest.param("new-outside", id="new-outside"),
    pytest.param("tracked-outside", id="tracked-outside"),
    pytest.param("refused-folder-record", id="refused-folder-record"),
    pytest.param("removed-folder-record", id="removed-folder-record"),
    pytest.param("inside-new", id="inside-new"),
    pytest.param("inside-tracked", id="inside-tracked"),
    pytest.param("generated", id="generated"),
    pytest.param("dirty-before", id="dirty-before"),
    pytest.param("subagent", id="subagent"),
    pytest.param("unwalled", id="unwalled"),
    pytest.param("no-record", id="no-record"),
    pytest.param("pairing", id="pairing"),
    pytest.param("fifo", id="fifo"),
    pytest.param("no-worktree", id="no-worktree"),
    pytest.param("bad-record", id="bad-record"),
    pytest.param("committed-outside", id="committed-outside"),
    pytest.param("unowned", id="unowned"),
    pytest.param("owns-inside", id="owns-inside"),
])
def test_shell_writes(request_tree, case):
    tree = request_tree
    team, request, env = tree.team, tree.root, tree.env
    files, git = tree.files, tree.git
    if case == "unwalled":
        env.pop("CODETEAM_SWT")
    if case in {"unowned", "owns-inside"}:
        env["CODETEAM_ZONE"] = "."
        files.write(tree.manifest, files.read_text(tree.manifest).replace('path = "zone"', 'path = "."\nowns = ["zone"]'))
        tree.put(team / "team/team.json", json.dumps({"lanes": {"zone": {"path": ".", "owns": ["zone"]},
                                                                "other": {"path": "other"}}}))
    if case == "no-worktree":
        request = team / "plain"
        files.ensure_folder(request)
    if case == "fifo":
        for name in ("other/fifo", "other/tracked.txt"):
            files.remove(request / name, missing_ok=True)
            files.special_modes[request / name] = stat.S_IFIFO | 0o600
        git.working(tree.work).files.pop("other/tracked.txt")
    rel = {"tracked-outside": "other/tracked.txt", "refused-folder-record": "other/tracked.txt",
           "removed-folder-record": "other/tracked.txt", "inside-new": "zone/new.txt",
           "inside-tracked": "zone/schema.json", "generated": "other/Generated.swift",
           "dirty-before": "other/tracked.txt", "fifo": "zone/new.txt",
           "owns-inside": "zone/new.txt", "unowned": "unowned/new.txt",
           "no-worktree": "new.txt"}.get(case, "other/new.txt")
    path = request / rel
    if case == "dirty-before":
        tree.change(rel, "previous work\n")
    command = "python3 /home/write.py"
    payload = {"tool_name": "Bash", "tool_input": {"command": command},
               "cwd": str(request), "tool_use_id": "call-1"}
    if case == "subagent":
        payload["agent_id"] = "agent-1"
    record = team / "workcrews/zone/ledger/shell-writes/call-1.json"
    quarantine = record.parent / "quarantine/call-1"
    if case == "bad-record":
        files.ensure_folder(record.parent)
        files.write(record, "{not json")
        result = tree.event("context", payload)
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert not files.exists(record)
        return
    if case != "no-record":
        pre = tree.event("pretool", payload)
        assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
    recorded = files.exists(record) and files.info(record).is_file
    if case == "refused-folder-record":
        tree.put(tree.record, json.dumps({"zone": "zone", "base": tree.base}))
    elif case == "removed-folder-record":
        files.remove(tree.record)
    if case == "no-worktree":
        tree.put(path, "call changed\n")
    else:
        if case == "generated":
            tree.change("zone/schema.json", "input changed\n")
        tree.change(rel, "call changed\n")
        if case == "committed-outside":
            tree.commit(tree.work, "call")
    if case == "pairing":
        other = tree.event("context", dict(payload, tool_use_id="call-2"))
        assert (other.returncode, other.stdout, other.stderr) == (0, "", "")
        assert files.read_text(path) == "call changed\n"
        assert files.exists(record) and files.info(record).is_file
    if case == "removed-folder-record":
        audit = tree.home / ".claude/audit/hook-events.log"
        before_log = files.read_text(audit) if files.exists(audit) else ""
    result = tree.event("context", payload)
    assert result.returncode == 0
    assert result.stderr == ""
    if case in {"inside-new", "inside-tracked", "generated", "unwalled", "no-record",
                "fifo", "no-worktree", "owns-inside", "removed-folder-record"}:
        assert result.stdout == ""
        if case == "removed-folder-record":
            assert "result=skip" in files.read_text(audit)[len(before_log):]
        if case == "no-worktree":
            assert not files.exists(record.parent)
        assert files.read_text(path) == "call changed\n"
        if case == "generated":
            assert files.read_text(request / "zone/schema.json") == "input changed\n"
        if case not in {"unwalled", "no-record", "no-worktree"}:
            assert recorded
            assert not files.exists(record)
        return
    assert result.stdout
    output = json.loads(result.stdout)
    assert output["decision"] == "block"
    reason = output["reason"]
    if case == "refused-folder-record":
        assert reason.startswith(f"Bash in `{request}`: ")
        assert str(tree.record) in reason
        assert "cannot be read" in reason
        assert "cut" in reason
        assert files.read_text(path) == "call changed\n"
        assert f"result=block | Bash in `{request}`:" in files.read_text(tree.home / ".claude/audit/hook-events.log")
        return
    assert str(path.relative_to(request)) in reason
    assert str(quarantine) in reason
    if case == "committed-outside":
        assert "commit" in reason.lower()
        assert "HEAD" in reason
        assert "removed" not in reason.lower()
        assert git.blob(tree.work, "HEAD:other/new.txt") == b"call changed\n"
    elif case == "tracked-outside":
        assert "restored" in reason.lower()
        assert git.working(tree.work).files[rel] == b"base\n"
        assert git.working(tree.work).index[rel] == b"base\n"
        patches = [folder + "/" + name for folder, _, names in files.walk(quarantine) for name in names]
        assert len(patches) == 1
        assert "-base" in files.read_text(patches[0])
        assert "+call changed" in files.read_text(patches[0])
    elif case == "dirty-before":
        assert "left" in reason.lower()
        assert files.read_text(path) == "call changed\n"
    else:
        assert "removed" in reason.lower()
        assert not files.exists(path)
        assert files.read_text(quarantine / path.relative_to(request)) == "call changed\n"
    assert recorded
    assert not files.exists(record)


@pytest.mark.parametrize("case", [
    pytest.param("zone-moved-soft", id="zone-moved-soft"),
    pytest.param("reset-hard-published", id="reset-hard-published"),
    pytest.param("zone-folder-write", id="zone-folder-write"),
    pytest.param("zone-folder-moved", id="zone-folder-moved"),
    pytest.param("zone-folder-other-process", id="zone-folder-other-process"),
])
def test_shell_writes_when_folder_moves(request_tree, case):
    tree = request_tree
    git, files = tree.git, tree.files
    repo, base = tree.repo, tree.base
    if case in {"zone-moved-soft", "reset-hard-published", "zone-folder-moved"}:
        git.working(repo).files["other/tracked.txt"] = b"published\n"
        git.stage(repo)
        published = git.commit_tree(repo, git.write_tree(repo), (base,), "published")
        git.restore(repo, ("other/tracked.txt",))
    if case == "reset-hard-published":
        tree.change("zone/work.txt", "request work\n")
        tree.commit(tree.work, "request work")
    if case.startswith("zone-folder"):
        folder = tree.team / "zwt/zone"
        git.add_worktree(repo, str(folder), base, detached=True)
        tree.link(folder, "zone")
    else:
        folder = tree.root
    if case == "zone-folder-other-process":
        tree.change("other/tracked.txt", "other process\n", folder)
    record_dir = tree.team / "workcrews/zone/ledger/shell-writes"
    for call_id in (["call-1", "call-2"] if case == "zone-folder-moved" else ["call-1"]):
        payload = {"tool_name": "Bash", "tool_input": {"command": "bash /home/move.sh"},
                   "cwd": str(folder), "tool_use_id": call_id}
        pre = tree.event("pretool", payload)
        assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
        if case == "zone-moved-soft":
            git.update_ref(repo, "refs/heads/zone/zone", published)
            git.update_ref(tree.work, "refs/heads/request/request-one", published)
        elif case in {"reset-hard-published", "zone-folder-moved"} and call_id == "call-1":
            git.reset(str(folder), published)
        elif case == "zone-folder-write":
            tree.change("other/new.txt", "call wrote\n", folder)
        elif case == "zone-folder-other-process":
            tree.change("other/docs.md", "call wrote\n", folder)
        result = tree.event("context", payload)
        assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
        assert not files.exists(record_dir / f"{call_id}.json")
        assert not files.exists(record_dir / "quarantine" / call_id)
    working = git.working(str(folder)).files
    if case == "zone-moved-soft":
        assert working["other/tracked.txt"] == b"base\n"
    elif case in {"reset-hard-published", "zone-folder-moved"}:
        assert working["other/tracked.txt"] == b"published\n"
    elif case == "zone-folder-write":
        assert working["other/new.txt"] == b"call wrote\n"
    else:
        assert working["other/tracked.txt"] == b"other process\n"
        assert working["other/docs.md"] == b"call wrote\n"
    if case == "zone-folder-moved":
        assert git.status(str(folder)) == {}


def test_shell_writes_with_hotfix_notice(request_tree):
    tree = request_tree
    request, files = tree.root, tree.files
    tree.put(tree.team / "land/wo/request-one.hotfix-notice", "Hotfix notice\nwith another line.\n")
    path = request / "other/new.txt"
    command = "python3 /home/write.py"
    payload = {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": str(request),
               "tool_use_id": "notice-call", "agent_id": "lead-id", "agent_type": "request-lead"}
    pre = tree.event("pretool", payload)
    assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
    tree.change("other/new.txt", "new\n")
    result = tree.event("context", payload)
    assert (result.returncode, result.stderr) == (0, "")
    output = json.loads(result.stdout)
    assert output.get("decision") == "block"
    assert "other/new.txt" in output["reason"]
    assert output["hookSpecificOutput"]["additionalContext"] == "Hotfix notice\nwith another line.\n"
    assert not files.exists(path)


@pytest.mark.parametrize("operation", ["resolve", "is_ancestor"])
def test_missing_head_logs_skip(request_tree, monkeypatch, operation):
    from dan.model.errors import GitError

    tree = request_tree
    payload = {"tool_name": "Bash", "tool_input": {"command": "python3 /home/write.py"},
               "cwd": tree.work, "tool_use_id": "missing-head"}
    record = tree.team / "workcrews/zone/ledger/shell-writes/missing-head.json"
    original = getattr(tree.git, operation)

    def missing(*args, **kwargs):
        # The fake also uses resolve(repo, revision) internally to implement other git verbs.
        if operation == "resolve" and len(args) != 1:
            return original(*args, **kwargs)
        raise GitError("missing commit", 128)

    with monkeypatch.context() as patch:
        patch.setattr(tree.git, operation, missing)
        pre = tree.event("pretool", payload)
        assert (pre.returncode, pre.stdout, pre.stderr) == (0, "", "")
        head = json.loads(tree.files.read_text(record))["head"]
        assert head == (None if operation == "resolve" else tree.base)
        tree.change("other/new.txt", "keep me")
        post = tree.event("context", payload)
    assert (post.returncode, post.stdout, post.stderr) == (0, "", "")
    assert not tree.files.exists(record)
    assert tree.files.read_text(tree.root / "other/new.txt") == "keep me"
    assert "result=skip | HEAD or the request base moved" in tree.files.read_text(
        tree.home / ".claude/audit/hook-events.log")
