# codechi:test zit
import json
from pathlib import Path
from unittest.mock import Mock

import pytest

from dan.fakes.team import RequestTeam
from dan.model.errors import GitError, JjError, ProcessError
from dan.model.process import Result
from dan.testing.landing_folders import folder_case


@pytest.mark.parametrize("case", [
    "landed", "uncontained", "unmatched", "replayed", "findings-held", "agent-clean", "agent-lookup-error", "agent-dirty",
    "agent-unique", "agent-unrecorded",
    "remove-fails", "unset", "unknown-remote", "mismatch",
    "Authentication failed", "could not read from remote",
    "does not appear to be a git repository", "Permission denied", "other git failure",
])
def test_land_zone(case, capsys):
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
    if case in ("replayed", "unmatched"):
        git.working(repo).files["change"] = b"joined work"
        git.stage(repo, ("change",))
        request_tip = git.commit_tree(repo, git.write_tree(repo), (base,), "request change")
        if case == "replayed":
            commit = git.commit(repo, "replayed change")
    ports.here = Path("/tool/bin")
    ports.files.ensure_folder("/tool/zone")
    ports.files.write_text("/tool/zone/zone.mk", "CLEAN_DIRS ?= cargo-target\n")
    ports.find_tool = lambda _: ("ccting", [])
    finding = {"kind": "security", "where": "app/file.py:7", "severity": 2, "text": "finding-token"}
    ports.zone_tool = lambda: type("Tool", (), {"review_findings": lambda self, tree: (
        [finding] if case == "findings-held" and Path(tree).name == "one" else [])})()
    held = team.dir / "security-held/app.jsonl"
    if case == "findings-held":
        ports.files.ensure_folder(held.parent)
        ports.files.write_text(held, json.dumps(finding) + "\n")
    ting_calls = []
    ports.proc.programs["ccting"] = lambda inv: (ting_calls.append(inv.argv) or 0, Result(0))
    ports.proc.programs["make"] = lambda _: (0, Result(0))
    ports.proc.programs["lsof"] = (Mock(side_effect=ProcessError("lookup failed")) if case == "agent-lookup-error"
                                   else lambda _: (0, Result(0)))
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
    if case == "uncontained":
        records.append(("unique", "app", True))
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
            tip = (git.commit_tree(repo, git.write_tree(repo), (), "unique") if wo == "unique"
                   else request_tip if case in ("replayed", "unmatched") and wo == "one" else base)
            git.update_ref(repo, f"refs/heads/req/{zone}/{wo}", tip)
            if wo == "unique":
                unique_tip = tip
        if case == "findings-held" and wo == "one":
            rec["findings_held"] = [["app/file.py:7", "finding-token"]]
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
    elif case not in ("landed", "uncontained", "unmatched", "replayed", "findings-held", "remove-fails") and not case.startswith("agent-"):
        git.push_ref = Mock(side_effect=GitError(case))
    landed = case in ("landed", "uncontained", "unmatched", "replayed", "findings-held", "remove-fails", "unset") or case.startswith("agent-")
    assert land_zone(ports, team, "app", commit) == (0 if landed else 7)
    removed = {"two"} if case in ("remove-fails", "unmatched") else {"one", "two"} if landed and case != "unset" else set()
    if case.startswith("agent-"):
        live = team.wo_file(case)
        retired = live.with_suffix(".retired.json")
        removed_agent = case == "agent-clean"
        assert ports.files.exists(team.root / "wo/app" / case) == (not removed_agent)
        assert ports.files.exists(live) == (not removed_agent and case != "agent-unrecorded")
        assert not ports.files.exists(retired)
        assert any(call.args[1] == f"rwt-{case}" for call in ports.history.remove_folder.call_args_list) == removed_agent
        if case == "agent-lookup-error":
            assert any(line.startswith(f"kept agent copy {case}:") and "live processes not checked" in line
                       for line in capsys.readouterr().err.splitlines())
    for wo, zone, _ in records:
        live = team.wo_file(wo)
        retired = live.with_suffix(".retired.json")
        tree = team.root / "wo" / zone / wo
        assert ports.files.exists(live) == (wo not in removed)
        assert ports.files.exists(tree) == (wo not in removed)
        assert not ports.files.exists(retired)
        if wo in removed:
            assert not any(call[1] == "uninit" and str(tree) in call for call in ting_calls)
    if removed:
        rows = [json.loads(line) for line in ports.files.read_text(team.dir / "landed.log").splitlines()]
        assert not any(row.get("landed") in (case, "unique") for row in rows)
        rows = [row for row in rows if row.get("landed") in ("one", "two")]
        assert len(rows) == len(removed)
        assert {row["landed"] for row in rows} == removed
        for row in rows:
            assert (row["zone"], row["commit"], row["ref"], row["sha"]) == (
                "app", commit, "refs/heads/zone/2.x/app", commit)
    if case == "replayed":
        assert not git.refs(repo, ("refs/heads/req/app/one",))
    if case == "unmatched":
        assert git.refs(repo, ("refs/heads/req/app/one",)) == {"refs/heads/req/app/one": request_tip}
        assert any(line.startswith("kept one:") and "req/app/one" in line
                   for line in capsys.readouterr().err.splitlines())
    if case == "uncontained":
        assert git.refs(repo, ("refs/heads/req/app/unique",)) == {"refs/heads/req/app/unique": unique_tip}
        assert all(call.args[1] != "unique" for call in ports.history.remove_folder.call_args_list)
    if case == "findings-held":
        assert ports.files.read_text(held) == json.dumps(finding) + "\n"
        assert not any("finding-token" in row[2] for row in team.notifications)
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
