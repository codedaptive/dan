# codechi:test zut
from pathlib import Path
from types import SimpleNamespace

import pytest
from branch_cases import branch_team as team
from branch_cases import git_program

LANES = {"lanes": {"cli": {}, "v2": {}, "pinned": {"ref": "abc"}}}
def test_kept_branches_v55_on_keeps_zone_branches_including_pinned(runtime_session, tmp_path):
    manifest = {"branch_keep": ["stable/1.0.x"], "land": {"enabled": True}}
    assert runtime_session.kept_branches(team(manifest, tmp_path), LANES) == {
        "main", "stable/1.0.x", "exchange", "integration", "lane/cli", "lane/v2",
        "zone/cli", "zone/v2", "zone/pinned", "zone/orc",
    }


@pytest.fixture
def fake_branch_git(runtime_session, monkeypatch):
    def run(argv, **kwargs):
        args = argv[3:]
        if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
            return SimpleNamespace(returncode=0, stdout=(
                "a main\nb exchange\nc integration\nd lane/cli\ne zone/cli\nf zone/stray\n"
            ))
        if args == ["ls-remote", "--heads", "origin"]:
            return SimpleNamespace(returncode=0, stdout=(
                "a refs/heads/main\nb refs/heads/exchange\nc refs/heads/integration\n"
                "d refs/heads/lane/cli\n"
            ))
        if args == ["ls-remote", "origin", "refs/backup/*"]:
            return SimpleNamespace(returncode=0, stdout=(
                "b\trefs/backup/exchange\nc\trefs/backup/integration\nd\trefs/backup/lane/cli\n"
            ))
        if args == ["worktree", "list", "--porcelain"]:
            return SimpleNamespace(returncode=0, stdout="")
        return SimpleNamespace(returncode=1, stdout="")

    runtime_session.ports.proc.programs["git"] = git_program(run)


@pytest.mark.parametrize("extra,unmirrored", [
    pytest.param([], ["zone/cli"], id="landing"),
])
def test_branch_leftovers_zone_bookmarks(runtime_session, tmp_path, fake_branch_git, extra, unmirrored):
    result = runtime_session.branch_leftovers(team({"land": {"enabled": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[0] == extra
    assert result[2] == unmirrored


@pytest.mark.parametrize("heads,backup,merge_base,expected,expected_behind", [
    ("", "a\trefs/backup/zone/cli\n", {}, [], []),
    ("a\trefs/heads/zone/cli\n", "", {}, ["zone/cli"], []),
    ("a\trefs/heads/zone/cli\n", "b\trefs/backup/zone/cli\n",
     {("merge-base", "b", "a"): "c\n"}, [], ["zone/cli"]),
    ("a\trefs/heads/zone/cli\n", "b\trefs/backup/zone/cli\n",
     {("merge-base", "b", "a"): ""}, [], ["zone/cli"]),
], ids=["matching-backup", "heads-without-backup", "nonancestor-backup", "backup-object-not-local"])
def test_branch_leftovers_v55_backup_match(runtime_session, tmp_path, branch_git, heads, backup, merge_base,
                                           expected, expected_behind):
    branch_git("a zone/cli\n", heads, backup, merge_base=merge_base)
    result = runtime_session.branch_leftovers(team({"land": {"enabled": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == expected
    assert result[6] == expected_behind


def test_branch_leftovers_v55_behind_is_sorted(runtime_session, branch_git):
    branch_git("a zone/v2\nc zone/cli\n", "", "b refs/backup/zone/v2\nd refs/backup/zone/cli\n",
               merge_base={("merge-base", "b", "a"): "b\n", ("merge-base", "d", "c"): "d\n"})
    result = runtime_session.branch_leftovers(team({"land": {"enabled": True}}, Path("/fixture")), {"lanes": {"v2": {}, "cli": {}}})
    assert result[2] == []
    assert result[6] == ["zone/cli", "zone/v2"]


def test_branch_leftovers_non_landing_mismatched_kept_heads_is_unmirrored(runtime_session, branch_git):
    calls = branch_git("a main\n", "b\trefs/heads/main\n")
    result = runtime_session.branch_leftovers(team({}, Path("/fixture")), {"lanes": {}})
    assert result[2] == ["main"]
    assert result[6] == []
    assert calls == [
        ["git", "-C", "/fixture", "worktree", "list", "--porcelain"],
        ["git", "-C", "/fixture", "for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"],
        ["git", "-C", "/fixture", "ls-remote", "--heads", "origin"],
    ]


@pytest.mark.parametrize("branch", ["main", "stable/1.0.x", "pin/tool", "release/next"])
def test_branch_leftovers_v55_heads_names_use_heads(runtime_session, tmp_path, branch_git, branch):
    branch_git(f"a {branch}\n", f"a\trefs/heads/{branch}\n")
    manifest = {"land": {"enabled": True}, "branch_keep": ["stable/1.0.x"], "branch_allow": ["release/*"]}
    result = runtime_session.branch_leftovers(team(manifest, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


@pytest.mark.parametrize("base,branch,heads", [
    ("main", "main", ""),
    ("main", "main", "b\trefs/heads/main\n"),
    ("main", "candidate", ""),
    ("main", "candidate", "b\trefs/heads/candidate\n"),
    ("develop", "main", ""),
    ("develop", "main", "b\trefs/heads/main\n"),
    ("develop", "candidate", ""),
    ("develop", "candidate", "b\trefs/heads/candidate\n"),
], ids=["main-base-main-missing", "main-base-main-different", "main-base-candidate-missing",
        "main-base-candidate-different", "develop-base-main-missing", "develop-base-main-different",
        "develop-base-candidate-missing", "develop-base-candidate-different"])
def test_branch_leftovers_v55_main_and_candidate(runtime_session, tmp_path, branch_git, base, branch, heads):
    branch_git(f"a {branch}\n", heads)
    t = team({"land": {"enabled": True}, "branch_keep": ["main", "candidate"]}, tmp_path)
    t.base = base
    result = runtime_session.branch_leftovers(t, {"lanes": {}})
    assert result[0] == []
    assert result[2] == []


def test_branch_leftovers_v55_extra_remote_stale_heads_and_orphan_backup(runtime_session, tmp_path, branch_git):
    branch_git(
        "",
        "a\trefs/heads/main\nb\trefs/heads/stable/1.0.x\nc\trefs/heads/pin/tool\n"
        "d\trefs/heads/zone/cli\ne\trefs/heads/integration\nf\trefs/heads/release/next\n",
        "g\trefs/backup/backup-only\n",
    )
    manifest = {"land": {"enabled": True}, "branch_keep": ["stable/1.0.x"], "branch_allow": ["release/*"]}
    result = runtime_session.branch_leftovers(team(manifest, tmp_path), {"lanes": {"cli": {}}})
    assert result[1] == ["refs/backup/backup-only", "zone/cli"]
    assert result[4] == 6


def test_branch_leftovers_v55_checked_out_non_kept_is_not_unmirrored(runtime_session, tmp_path, branch_git):
    branch_git("a worktree-x\n", "", worktrees="branch refs/heads/worktree-x\n")
    result = runtime_session.branch_leftovers(team({"land": {"enabled": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


def test_branch_leftovers_v55_checked_out_non_kept_heads_copy_is_extra_remote(runtime_session, tmp_path, branch_git):
    branch_git(
        "a worktree-x\n", "a\trefs/heads/worktree-x\n",
        worktrees="worktree /x\nbranch refs/heads/worktree-x\n",
    )
    result = runtime_session.branch_leftovers(team({"land": {"enabled": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[1] == ["worktree-x"]
    assert result[2] == []


def test_branch_leftovers_non_landing_keeps_heads_results_and_git_calls(runtime_session, tmp_path, branch_git):
    calls = branch_git(
        "a main\nb integration\nc zone/cli\nd worktree-x\ne stray\n",
        "a\trefs/heads/main\nb\trefs/heads/integration\nc\trefs/heads/zone/cli\nf\trefs/heads/ghost\n",
        worktrees="branch refs/heads/worktree-x\n",
    )
    result = runtime_session.branch_leftovers(team({}, tmp_path), {"lanes": {"cli": {}}})
    assert result == (["stray", "zone/cli"], ["ghost", "zone/cli"], [], 5, 4, 3, [], [])
    assert calls == [
        ["git", "-C", str(tmp_path), "worktree", "list", "--porcelain"],
        ["git", "-C", str(tmp_path), "for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"],
        ["git", "-C", str(tmp_path), "ls-remote", "--heads", "origin"],
    ]


@pytest.fixture
def fake_sweep_git(runtime_session, monkeypatch):
    def run(argv, **kwargs):
        args = argv[3:]
        if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
            return SimpleNamespace(returncode=0, stdout=(
                "a main\nb exchange\nc integration\nd lane/cli\ne zone/cli\nf worktree-x\n"
            ))
        if args == ["for-each-ref", "--merged=zone/cli", "--format=%(refname:short)", "refs/heads"]:
            return SimpleNamespace(returncode=0, stdout="worktree-x\n")
        if args == ["cat-file", "-e", "f^{commit}"]:
            return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        if args == ["merge-base", "--is-ancestor", "f", "zone/cli"]:
            return SimpleNamespace(returncode=0, stdout=b"", stderr=b"")
        return SimpleNamespace(returncode=1, stdout=b"", stderr=b"")

    runtime_session.ports.proc.programs["git"] = git_program(run)


def test_sweep_landed_branches_v55_on_reports_branch_merged_into_zone(runtime_session, tmp_path, fake_sweep_git, monkeypatch):
    messages = []
    monkeypatch.setattr("dan.runtime.output.Output.say_line", lambda session, line: messages.append(line))
    count = runtime_session.sweep_landed_branches(
        team({"land": {"enabled": True}}, tmp_path), {"lanes": {"cli": {}}}, dry_run=True,
    )
    assert count == 1
    assert messages == ["would delete landed branch worktree-x (here)"]


@pytest.fixture
def backup_sweep(runtime_session, monkeypatch):
    def install(local="", backups=None, landed=True, delete_failure=False, worktrees="", unlanded_sha=None):
        calls, messages, backup_calls = [], [], []

        def fake(t, repo):
            backup_calls.append((t, repo))
            return backups or {}

        def run(argv, **kwargs):
            calls.append(argv)
            args = argv[3:]
            output = ""
            rc = 0
            if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
                output = "base main\n" + local
            elif args == ["worktree", "list", "--porcelain"]:
                output = worktrees
            elif args[:2] == ["merge-base", "--is-ancestor"]:
                rc = 0 if landed and args[2] != unlanded_sha else 1
            elif args[:4] == ["push", "-q", "origin", "--delete"] and delete_failure:
                rc = 1
            return SimpleNamespace(returncode=rc, stdout=output, stderr="fatal: denied\n")

        runtime_session.ports.proc.programs["git"] = git_program(run)
        monkeypatch.setattr("dan.runtime.backups.Backups.sweep_backups", lambda session, t, repo: fake(t, repo))
        monkeypatch.setattr("dan.runtime.output.Output.say_line", lambda session, line: messages.append(line))
        return calls, messages, backup_calls
    return install


def backup_team():
    t = team({"land": {"enabled": True}}, Path("/fixture"))
    t.backup = True
    return t


def test_sweep_keeps_retired_work_order_branch(runtime_session, tmp_path, capsys):
    t = team({"land": {"enabled": True}}, tmp_path)
    t.root, t.backup = tmp_path, True
    wo_dir = Path(t.root) / "land" / "wo"
    runtime_session.ports.files.ensure_folder(wo_dir)
    runtime_session.ports.files.write_text(wo_dir / "x.retired.json", '{}')
    calls = []

    def run(argv, **kwargs):
        calls.append(argv)
        args = argv[3:]
        output = ""
        if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
            output = "base main\na wo/cli/x\n"
        elif args == ["ls-remote", "--heads", "origin"]:
            output = "a refs/heads/wo/cli/x\n"
        elif args[:2] == ["for-each-ref", "--merged=main"]:
            output = "wo/cli/x\n"
        return SimpleNamespace(returncode=0, stdout=output, stderr="")

    runtime_session.ports.proc.programs["git"] = git_program(run)
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, dry_run=False)
    assert ["git", "-C", str(tmp_path), "branch", "-D", "wo/cli/x"] not in calls
    assert not any(call[3:4] == ["push"] for call in calls)
    assert "wo/cli/x" not in capsys.readouterr().out


def test_sweep_deletes_landed_local_and_backup(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(local="a worktree-a\n", backups={"worktree-a": "a"})
    runtime_session.sweep_landed_branches(backup_team(), {"lanes": {}}, False)
    assert ["git", "-C", "/fixture", "branch", "-D", "worktree-a"] in calls
    assert ["git", "-C", "/fixture", "push", "-q", "origin", "--delete", "refs/backup/worktree-a"] in calls
    assert messages == ["deleted landed branch worktree-a (here and GitHub backup)"]


def test_sweep_deletes_landed_orphan_backup_by_full_ref(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"})
    runtime_session.sweep_landed_branches(backup_team(), {"lanes": {}}, False)
    assert ["git", "-C", "/fixture", "push", "-q", "origin", "--delete", "refs/backup/worktree-a"] in calls
    assert messages == ["deleted landed branch worktree-a (GitHub backup)"]


@pytest.mark.parametrize("backups,unlanded_sha,dry_run,delete,expected_messages", [
    ({"branches/lane/a": "a"}, None, False, True,
     ["deleted landed branch branches/lane/a (GitHub backup)"]),
    ({"branches/lane/a": "a", "branches/lane/b": "b"}, "b", False, True,
     ["deleted landed branch branches/lane/a (GitHub backup)"]),
    ({"branches/lane/a": "a"}, None, True, False,
     ["would delete landed branch branches/lane/a (GitHub backup)"]),
], ids=["landed", "unlanded", "dry-run"])
def test_sweep_landed_legacy_branch_backups(runtime_session, backup_sweep, backups, unlanded_sha, dry_run,
                                             delete, expected_messages):
    calls, messages, _ = backup_sweep(backups=backups, unlanded_sha=unlanded_sha)
    runtime_session.sweep_landed_branches(backup_team(), {"lanes": {}}, dry_run)
    assert messages == expected_messages
    assert [call for call in calls if call[3:4] == ["push"]] == (
        [["git", "-C", "/fixture", "push", "-q", "origin", "--delete", "refs/backup/branches/lane/a"]]
        if delete else []
    )


def test_sweep_calls_backup_reader_when_backup_enabled_and_origin_exists(runtime_session, backup_sweep):
    _, _, backup_calls = backup_sweep()
    t = backup_team()
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, False)
    assert backup_calls == [(t, "/fixture")]


def test_sweep_does_not_call_backup_reader_when_backup_disabled(runtime_session, backup_sweep):
    _, _, backup_calls = backup_sweep()
    t = backup_team()
    t.backup = False
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, False)
    assert backup_calls == []


def test_sweep_dry_run_reports_orphan_without_push(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"})
    runtime_session.sweep_landed_branches(backup_team(), {"lanes": {}}, True)
    assert not any(call[3:4] == ["push"] for call in calls)
    assert messages == ["would delete landed branch worktree-a (GitHub backup)"]


def test_sweep_unlanded_local_keeps_landed_backup(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(local="a worktree-a\n", backups={"worktree-a": "b"}, unlanded_sha="a")
    runtime_session.sweep_landed_branches(backup_team(), {"lanes": {}}, False)
    assert not any(call[3:4] in (["push"], ["branch"]) for call in calls)
    assert messages == []


def test_sweep_backup_delete_failure_reports_full_ref(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"}, delete_failure=True)
    runtime_session.sweep_landed_branches(backup_team(), {"lanes": {}}, False)
    assert ["git", "-C", "/fixture", "push", "-q", "origin", "--delete", "refs/backup/worktree-a"] in calls
    assert messages == ["kept worktree-a on GitHub: deleting refs/backup/worktree-a there failed (fatal: denied)"]


def test_sweep_keeps_checked_out_backup(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"}, worktrees="branch refs/heads/worktree-a\n")
    runtime_session.sweep_landed_branches(backup_team(), {"lanes": {}}, False)
    assert not any(call[3:4] == ["push"] for call in calls)
    assert messages == []
