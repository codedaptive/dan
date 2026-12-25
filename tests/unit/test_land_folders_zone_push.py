# codechi:test zit
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.model.errors import GitError, JjError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("case", [
    "empty", "ancestor", "same", "unknown", "diverged", "replay-absent", "replay-ancestor",
    "replay-diverged", "replay-same", "replay-unknown", "no-merge-base", "named-base",
    "canonical-priority", "checkpoint", "unset", "refused", "mismatch",
])
def test_push_to_remote(case):
    from dan.landing.folders.remote_push import push_to_remote

    ports = folder_case()
    team = RequestTeam(ports)
    git = ports.git_history
    repo, remote = str(team.repo), "/remote"
    git.init(repo)
    git.init(remote)
    base = git.commit(repo, "base", allow_empty=True)
    commit = git.commit(repo, "tip", allow_empty=True)
    zone_ref = "refs/heads/zone/2.x/app"
    replay_ref = f"refs/heads/zone-replay/2.x/app/{base}"
    checkpoint = f"refs/heads/checkpoint/2.x/app/19700101T000140Z-{commit[:12]}"
    team.m["land"] = {"zone_remote": remote}
    git.update_ref(repo, "refs/heads/main", base)
    if case == "named-base":
        team.m["base"] = "release"
        git.update_ref(repo, "refs/heads/release", base)
        git.update_ref(repo, "refs/heads/main", git.commit_tree(repo, git.write_tree(repo), (), "unrelated main"))
    if case == "no-merge-base":
        git.update_ref(repo, "refs/heads/main", git.commit_tree(repo, git.write_tree(repo), (), "unrelated main"))
    other = git.commit_tree(repo, git.write_tree(repo), (base,), "other")
    if case in ("ancestor", "same", "canonical-priority", "checkpoint"):
        git.push_ref(repo, remote, zone_ref, commit if case == "same" else base)
    elif case in ("diverged", "replay-absent", "replay-ancestor", "replay-diverged", "replay-same",
                  "replay-unknown", "no-merge-base", "named-base"):
        git.push_ref(repo, remote, zone_ref, other)
    elif case == "unknown":
        remote_only = git.commit(remote, "remote only", allow_empty=True)
        git.update_ref(remote, zone_ref, remote_only)
    if case in ("replay-ancestor", "replay-diverged", "replay-same", "canonical-priority", "checkpoint"):
        existing = {"replay-ancestor": base, "replay-diverged": other,
                    "replay-same": commit, "canonical-priority": other, "checkpoint": other}[case]
        git.push_ref(repo, remote, replay_ref, existing)
    elif case == "replay-unknown":
        remote_only = git.commit(remote, "remote only", allow_empty=True)
        git.update_ref(remote, replay_ref, remote_only)
    before = git.refs(remote, (zone_ref, replay_ref))
    if case == "unset":
        team.m["land"].pop("zone_remote")
    elif case == "refused":
        team.m["land"]["zone_remote"] = "/missing"
    elif case == "mismatch":
        read = git.remote_refs
        calls = 0

        def remote_refs(*args, _read=read, **kwargs):
            nonlocal calls
            calls += 1
            return _read(*args, **kwargs) if calls == 1 else {zone_ref: base}

        git.remote_refs = remote_refs
    events = []
    read = git.remote_refs
    push_ref = git.push_ref

    def observe_read(*args, **kwargs):
        events.append("read")
        return read(*args, **kwargs)

    def observe_push(*args, **kwargs):
        events.append("push")
        return push_ref(*args, **kwargs)

    git.remote_refs = observe_read
    push = Mock(side_effect=observe_push)
    git.push_ref = push
    if case in ("unset", "refused", "mismatch"):
        with pytest.raises(GitError):
            push_to_remote(ports, team, "app", commit, to_zone=True)
        if case != "mismatch":
            assert git.refs(remote, (zone_ref,)) == {}
        return
    if case in ("replay-diverged", "replay-unknown", "no-merge-base", "checkpoint"):
        ref = checkpoint
    elif case in ("unknown", "diverged", "replay-absent", "replay-ancestor", "replay-same", "named-base"):
        ref = replay_ref
    else:
        ref = zone_ref
    assert push_to_remote(ports, team, "app", commit, to_zone=case != "checkpoint") == (ref, commit)
    assert events and events[-1] == "read"
    assert git.remote_refs(repo, remote, (ref,)) == {ref: commit}
    after = git.refs(remote, (zone_ref, replay_ref))
    for unchanged in ({zone_ref, replay_ref} - {ref}):
        assert after.get(unchanged) == before.get(unchanged)
    if case in ("same", "replay-same"):
        push.assert_not_called()
    else:
        assert push.call_count == 1
        assert not push.call_args.kwargs.get("force", False)


@pytest.mark.parametrize("case", [
    "landed", "agent-clean", "agent-dirty", "agent-unique", "agent-unrecorded",
    "remove-fails", "unset", "unknown-remote", "mismatch",
    "Authentication failed", "could not read from remote",
    "does not appear to be a git repository", "Permission denied", "other git failure",
])
def test_land_zone(case):
    from dan.landing.folders.zone_push import land_zone
    from dan.landing.shared.seat_recipient import seat_recipient

    ports = folder_case(now=lambda: "now", security_findings=lambda _: [])
    team = RequestTeam(ports)
    team.m["land"] = {"enabled": True, "zone_remote": "/remote"}
    git = ports.git_history
    repo = str(team.repo)
    git.init(repo)
    git.init("/remote")
    base = git.commit(repo, "base", allow_empty=True)
    commit = git.commit(repo, "zone tip", allow_empty=True)
    ports.here = Path("/tool/bin")
    ports.files.ensure_folder("/tool/zone")
    ports.files.write_text("/tool/zone/zone.mk", "CLEAN_DIRS ?= cargo-target\n")
    ports.find_tool = lambda _: ("ccting", [])
    ports.zone_tool = lambda: type("Tool", (), {"review_findings": lambda self, _: []})()
    ting_calls = []
    ports.proc.programs["ccting"] = lambda inv: (ting_calls.append(inv.argv) or 0, Result(0))
    ports.proc.programs["make"] = lambda _: (0, Result(0))
    def git_command(inv):
        if "status" in inv.argv:
            status = git.status(str(inv.cwd))
            return 0, Result(0, b"".join(f"{code} {name}\0".encode() for name, code in status.items()))
        return 0, Result(0, str(inv.cwd).encode())

    ports.proc.programs["git"] = git_command
    if case.startswith("agent-"):
        tree = team.root / "wo/app" / case
        workspace = f"rwt-{case}"
        head = git.commit_tree(repo, git.write_tree(repo), (), "unrelated") if case == "agent-unique" else base
        ports.files.ensure_folder(tree)
        ports.files.write_text(tree / ".git", "worktree")
        git.add_worktree(repo, str(tree), head, branch=f"req/app/{workspace}")
        if case != "agent-unrecorded":
            team.save_wo({"wo": case, "zone": "app", "tree": str(tree), "workspace": workspace})
        if case == "agent-dirty":
            git.working(str(tree)).files["unsaved"] = b"work"
    records = [("one", "app", True), ("two", "app", True),
               ("waiting", "app", False), ("other", "web", True)]
    for wo, zone, joined in records:
        tree = team.root / "wo" / zone / wo
        ports.files.ensure_folder(tree)
        ports.files.write_text(tree / ".git", "worktree")
        ports.files.ensure_folder(tree / "cargo-target")
        ports.files.write_text(tree / "cargo-target/output", "output")
        ports.files.write_text(tree / ".test-record-one", "result")
        rec = {"wo": wo, "zone": zone, "workspace": wo, "tree": str(tree)}
        if joined:
            rec["joined"] = "joined"
        team.save_wo(rec)

    def remove(repo_arg, workspace):
        if case == "remove-fails" and workspace == "one":
            raise JjError("cannot remove one")
        folder = team.root / "wo" / "app" / workspace.removeprefix("rwt-")
        if workspace.startswith("rwt-agent-"):
            git.remove_worktree(repo, str(folder), force=1)
        ports.files.remove_tree(folder)

    ports.history.remove_folder = Mock(side_effect=remove)
    read_remote = git.remote_refs
    reads = 0

    def observe_remote(*args, **kwargs):
        nonlocal reads
        reads += 1
        if reads > 1:
            assert all(ports.files.exists(team.wo_file(wo)) for wo, _, _ in records)
            if case.startswith("agent-") and case != "agent-unrecorded":
                assert ports.files.exists(team.wo_file(case))
            ports.history.remove_folder.assert_not_called()
        return read_remote(*args, **kwargs)

    git.remote_refs = observe_remote
    if case == "unset":
        team.m["land"].pop("zone_remote")
    elif case == "unknown-remote":
        team.m["land"]["zone_remote"] = "/missing"
    elif case == "mismatch":
        read = git.remote_refs
        calls = 0

        def remote_refs(*args, **kwargs):
            nonlocal calls
            calls += 1
            return read(*args, **kwargs) if calls == 1 else {"refs/heads/zone/2.x/app": "wrong"}

        git.remote_refs = remote_refs
    elif case not in ("landed", "remove-fails") and not case.startswith("agent-"):
        git.push_ref = Mock(side_effect=GitError(case))
    landed = case in ("landed", "remove-fails", "unset") or case.startswith("agent-")
    assert land_zone(ports, team, "app", commit) == (0 if landed else 7)
    removed = {"two"} if case == "remove-fails" else {"one", "two"} if landed and case != "unset" else set()
    if case.startswith("agent-"):
        live = team.wo_file(case)
        retired = live.with_suffix(".retired.json")
        removed_agent = case == "agent-clean"
        assert ports.files.exists(team.root / "wo/app" / case) == (not removed_agent)
        assert ports.files.exists(live) == (not removed_agent and case != "agent-unrecorded")
        assert ports.files.exists(retired) == removed_agent
        if removed_agent:
            assert json.loads(ports.files.read_text(retired))["removed_by"] == "landed"
        assert any(call.args[1] == f"rwt-{case}" for call in ports.history.remove_folder.call_args_list) == removed_agent
    for wo, zone, _ in records:
        live = team.wo_file(wo)
        retired = live.with_suffix(".retired.json")
        tree = team.root / "wo" / zone / wo
        assert ports.files.exists(live) == (wo not in removed)
        assert ports.files.exists(tree) == (wo not in removed)
        assert ports.files.exists(retired) == (wo in removed)
        if wo in removed:
            assert json.loads(ports.files.read_text(retired))["removed_by"] == "landed"
            assert ("ccting", "project", "remove", str(tree)) in ting_calls
            assert ("ccting", "uninit", "--force", str(tree)) in ting_calls
    if removed:
        rows = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
        rows = [row for row in rows if row.get("landed") in ("one", "two")]
        assert len(rows) == len(removed)
        assert {row["landed"] for row in rows} == removed
        for row in rows:
            assert (row["zone"], row["commit"], row["ref"], row["sha"]) == (
                "app", commit, "refs/heads/zone/2.x/app", commit)
    if case == "unset":
        assert len(team.notifications) == 1
        assert team.notifications[0][0] == seat_recipient(team.m, "orc")
        assert land_zone(ports, team, "app", commit) == 0
        assert len(team.notifications) == 1
    elif not landed:
        assert any(row[0] == seat_recipient(team.m, "orc") for row in team.notifications)
        if case not in ("unknown-remote", "mismatch"):
            assert any(case in row[2] for row in team.notifications)
            assert any(row[0] == "creator" for row in team.notifications) == (case != "other git failure")
