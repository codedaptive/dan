import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
LANES = {"lanes": {"cli": {}, "v2": {}, "pinned": {"ref": "abc"}}}
OFF_MANIFESTS = [
    {"branch_keep": ["stable/1.0.x"]},
    {"branch_keep": ["stable/1.0.x"], "land": {}},
    {"branch_keep": ["stable/1.0.x"], "land": {"v55": False}},
    {"branch_keep": ["stable/1.0.x"], "land": {"v55": "true"}},
    {"branch_keep": ["stable/1.0.x"], "land": {"v55": 1}},
]


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in (
            "CT_COMPACT_HOURS",
            "CT_EXIT_HOURS",
            "CT_SWAP_IDLE_MIN",
            "CT_API_RESUME_PER_RUN",
        ):
            os.environ.pop(name, None)
        loader = importlib.machinery.SourceFileLoader("codeteam", str(ROOT / "bin" / "codeteam"))
        spec = importlib.util.spec_from_loader(loader.name, loader)
        module = importlib.util.module_from_spec(spec)
        loader.exec_module(module)
        return module
    finally:
        sys.dont_write_bytecode = dont_write_bytecode
        os.environ.clear()
        os.environ.update(environment)


def team(manifest, repo):
    return SimpleNamespace(
        m=manifest, repo=repo, base="main", lab=False, exchange="exchange",
        integration="integration", prefix="lane/", product="codeteam",
        backup=False, target="exchange",
    )


@pytest.mark.parametrize("manifest", OFF_MANIFESTS, ids=["absent", "missing", "false", "string", "integer"])
def test_kept_branches_v55_off_preserves_existing_set(codeteam, tmp_path, manifest):
    assert codeteam.kept_branches(team(manifest, tmp_path), LANES) == {
        "main", "stable/1.0.x", "exchange", "integration", "lane/cli", "lane/v2",
    }


def test_kept_branches_v55_on_keeps_zone_branches_including_pinned(codeteam, tmp_path):
    manifest = {"branch_keep": ["stable/1.0.x"], "land": {"v55": True}}
    assert codeteam.kept_branches(team(manifest, tmp_path), LANES) == {
        "main", "stable/1.0.x", "exchange", "integration", "lane/cli", "lane/v2",
        "zone/cli", "zone/v2", "zone/pinned", "zone/orc",
    }


@pytest.fixture
def fake_branch_git(codeteam, monkeypatch):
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

    monkeypatch.setattr(codeteam, "subprocess", SimpleNamespace(run=run))


def test_branch_leftovers_v55_on_excludes_lane_zone_from_extra(codeteam, tmp_path, fake_branch_git):
    # D417 (production, merge 14): on a v5.5 team no local zone/* is outside the rule, a lane's or not.
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[0] == []


def test_branch_leftovers_v55_on_reports_a_lane_zone_without_backup_unmirrored(codeteam, tmp_path, fake_branch_git):
    # S-23: a v5.5 team's backup copies zone/* to refs/backup/*, so a kept zone/<lane> with no copy there is unmirrored.
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == ["zone/cli"]


def test_branch_leftovers_v55_off_lists_zone_branches_as_extra(codeteam, tmp_path, fake_branch_git):
    result = codeteam.branch_leftovers(team({"land": {"v55": False}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[0] == ["zone/cli", "zone/stray"]


def test_branch_leftovers_v55_off_does_not_report_zone_as_unmirrored(codeteam, tmp_path, fake_branch_git):
    result = codeteam.branch_leftovers(team({"land": {"v55": False}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


@pytest.fixture
def branch_git(codeteam, monkeypatch):
    def install(local, heads, backup="", worktrees="", merge_base=None):
        calls = []
        responses = {
            ("worktree", "list", "--porcelain"): worktrees,
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"): local,
            ("ls-remote", "--heads", "origin"): heads,
            ("ls-remote", "origin", "refs/backup/*"): backup,
        }

        responses.update(merge_base or {})

        def run(argv, **kwargs):
            calls.append(argv)
            args = tuple(argv[3:])
            if args not in responses:
                pytest.fail(f"unexpected git call: {argv}")
            return SimpleNamespace(returncode=0, stdout=responses[args])

        monkeypatch.setattr(codeteam, "subprocess", SimpleNamespace(run=run))
        return calls

    return install


def test_branch_leftovers_v55_matching_backup_is_mirrored(codeteam, tmp_path, branch_git):
    branch_git("a zone/cli\n", "", "a\trefs/backup/zone/cli\n")
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


def test_branch_leftovers_v55_heads_copy_without_backup_is_unmirrored(codeteam, tmp_path, branch_git):
    branch_git("a zone/cli\n", "a\trefs/heads/zone/cli\n")
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == ["zone/cli"]


def test_branch_leftovers_v55_mismatched_backup_is_unmirrored(codeteam, tmp_path, branch_git):
    # The backup is not an ancestor of the local tip.
    branch_git("a zone/cli\n", "a\trefs/heads/zone/cli\n", "b\trefs/backup/zone/cli\n",
               merge_base={("merge-base", "b", "a"): "c\n"})
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == ["zone/cli"]


def test_branch_leftovers_v55_ancestor_backup_is_behind(codeteam, branch_git):
    branch_git("a zone/cli\n", "", "b\trefs/backup/zone/cli\n",
               merge_base={("merge-base", "b", "a"): "b\n"})
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, Path("/fixture")), {"lanes": {"cli": {}}})
    assert result[2] == []
    assert result[6] == ["zone/cli"]


def test_branch_leftovers_v55_behind_is_sorted(codeteam, branch_git):
    branch_git("a zone/v2\nc zone/cli\n", "", "b refs/backup/zone/v2\nd refs/backup/zone/cli\n",
               merge_base={("merge-base", "b", "a"): "b\n", ("merge-base", "d", "c"): "d\n"})
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, Path("/fixture")), {"lanes": {"v2": {}, "cli": {}}})
    assert result[2] == []
    assert result[6] == ["zone/cli", "zone/v2"]


def test_branch_leftovers_v55_backup_object_not_local_is_unmirrored(codeteam, branch_git):
    branch_git("a zone/cli\n", "", "b\trefs/backup/zone/cli\n",
               merge_base={("merge-base", "b", "a"): ""})
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, Path("/fixture")), {"lanes": {"cli": {}}})
    assert result[2] == ["zone/cli"]
    assert result[6] == []


def test_branch_leftovers_v54_mismatched_kept_heads_is_unmirrored(codeteam, branch_git):
    calls = branch_git("a main\n", "b\trefs/heads/main\n")
    result = codeteam.branch_leftovers(team({"land": {"v55": False}}, Path("/fixture")), {"lanes": {}})
    assert result[2] == ["main"]
    assert result[6] == []
    assert calls == [
        ["git", "-C", "/fixture", "worktree", "list", "--porcelain"],
        ["git", "-C", "/fixture", "for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"],
        ["git", "-C", "/fixture", "ls-remote", "--heads", "origin"],
    ]


@pytest.mark.parametrize("branch", ["main", "stable/1.0.x", "pin/tool", "release/next"])
def test_branch_leftovers_v55_heads_names_use_heads(codeteam, tmp_path, branch_git, branch):
    branch_git(f"a {branch}\n", f"a\trefs/heads/{branch}\n")
    manifest = {"land": {"v55": True}, "branch_keep": ["stable/1.0.x"], "branch_allow": ["release/*"]}
    result = codeteam.branch_leftovers(team(manifest, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


def test_branch_leftovers_v55_extra_remote_stale_heads_and_orphan_backup(codeteam, tmp_path, branch_git):
    branch_git(
        "",
        "a\trefs/heads/main\nb\trefs/heads/stable/1.0.x\nc\trefs/heads/pin/tool\n"
        "d\trefs/heads/zone/cli\ne\trefs/heads/integration\nf\trefs/heads/release/next\n",
        "g\trefs/backup/backup-only\n",
    )
    manifest = {"land": {"v55": True}, "branch_keep": ["stable/1.0.x"], "branch_allow": ["release/*"]}
    result = codeteam.branch_leftovers(team(manifest, tmp_path), {"lanes": {"cli": {}}})
    assert result[1] == ["integration", "refs/backup/backup-only", "zone/cli"]
    assert result[4] == 6


def test_branch_leftovers_v55_checked_out_non_kept_is_not_unmirrored(codeteam, tmp_path, branch_git):
    branch_git("a worktree-x\n", "", worktrees="branch refs/heads/worktree-x\n")
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


def test_branch_leftovers_v55_checked_out_non_kept_heads_copy_is_extra_remote(codeteam, tmp_path, branch_git):
    branch_git(
        "a worktree-x\n", "a\trefs/heads/worktree-x\n",
        worktrees="worktree /x\nbranch refs/heads/worktree-x\n",
    )
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[1] == ["worktree-x"]
    assert result[2] == []


def test_branch_leftovers_v54_keeps_heads_results_and_git_calls(codeteam, tmp_path, branch_git):
    calls = branch_git(
        "a main\nb integration\nc zone/cli\nd worktree-x\ne stray\n",
        "a\trefs/heads/main\nb\trefs/heads/integration\nc\trefs/heads/zone/cli\nf\trefs/heads/ghost\n",
        worktrees="branch refs/heads/worktree-x\n",
    )
    result = codeteam.branch_leftovers(team({"land": {"v55": False}}, tmp_path), {"lanes": {"cli": {}}})
    assert result == (["stray", "zone/cli"], ["ghost", "zone/cli"], [], 5, 4, 3, [])
    assert calls == [
        ["git", "-C", str(tmp_path), "worktree", "list", "--porcelain"],
        ["git", "-C", str(tmp_path), "for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"],
        ["git", "-C", str(tmp_path), "ls-remote", "--heads", "origin"],
    ]


@pytest.fixture
def fake_sweep_git(codeteam, monkeypatch):
    def run(argv, **kwargs):
        args = argv[3:]
        if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
            return SimpleNamespace(returncode=0, stdout=(
                "a main\nb exchange\nc integration\nd lane/cli\ne zone/cli\nf worktree-x\n"
            ))
        if args == ["for-each-ref", "--merged=zone/cli", "--format=%(refname:short)", "refs/heads"]:
            return SimpleNamespace(returncode=0, stdout="worktree-x\n")
        if args == ["cat-file", "-e", "f^{commit}"]:
            return SimpleNamespace(returncode=0, stdout="")
        if args == ["merge-base", "--is-ancestor", "f", "zone/cli"]:
            return SimpleNamespace(returncode=0, stdout="")
        return SimpleNamespace(returncode=1, stdout="")

    monkeypatch.setattr(codeteam, "subprocess", SimpleNamespace(run=run))


def test_sweep_landed_branches_v55_on_reports_branch_merged_into_zone(codeteam, tmp_path, fake_sweep_git, monkeypatch):
    messages = []
    monkeypatch.setattr(codeteam, "say_line", messages.append)
    count = codeteam.sweep_landed_branches(
        team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}}, dry_run=True,
    )
    assert count == 1
    assert messages == ["would delete landed branch worktree-x (here)"]


def test_sweep_landed_branches_v55_off_ignores_branch_merged_into_zone(codeteam, tmp_path, fake_sweep_git, monkeypatch):
    messages = []
    monkeypatch.setattr(codeteam, "say_line", messages.append)
    count = codeteam.sweep_landed_branches(
        team({"land": {"v55": False}}, tmp_path), {"lanes": {"cli": {}}}, dry_run=True,
    )
    assert count == 0
    assert messages == []


@pytest.fixture
def backup_sweep(codeteam, monkeypatch):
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

        monkeypatch.setattr(codeteam, "subprocess", SimpleNamespace(run=run))
        monkeypatch.setattr(codeteam, "sweep_backups", fake)
        monkeypatch.setattr(codeteam, "say_line", messages.append)
        return calls, messages, backup_calls
    return install


def backup_team(v55):
    t = team({"land": {"v55": v55}}, Path("/fixture"))
    t.backup = True
    return t


def test_sweep_deletes_landed_orphan_backup_by_full_ref(codeteam, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"})
    codeteam.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert ["git", "-C", "/fixture", "push", "-q", "origin", "--delete", "refs/backup/worktree-a"] in calls
    assert messages == ["deleted landed branch worktree-a (GitHub backup)"]


def test_sweep_keeps_unlanded_orphan_backup(codeteam, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"}, landed=False)
    codeteam.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert not any(call[3:4] == ["push"] for call in calls)
    assert messages == []


def test_sweep_deletes_landed_local_and_backup(codeteam, backup_sweep):
    calls, messages, _ = backup_sweep(local="a worktree-a\n", backups={"worktree-a": "a"})
    codeteam.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert ["git", "-C", "/fixture", "branch", "-D", "worktree-a"] in calls
    assert ["git", "-C", "/fixture", "push", "-q", "origin", "--delete", "refs/backup/worktree-a"] in calls
    assert messages == ["deleted landed branch worktree-a (here and GitHub backup)"]


def test_sweep_calls_backup_reader_when_backup_enabled_and_origin_exists(codeteam, backup_sweep):
    _, _, backup_calls = backup_sweep()
    t = backup_team(True)
    codeteam.sweep_landed_branches(t, {"lanes": {}}, False)
    assert backup_calls == [(t, "/fixture")]


def test_sweep_does_not_call_backup_reader_when_backup_disabled(codeteam, backup_sweep):
    _, _, backup_calls = backup_sweep()
    t = backup_team(True)
    t.backup = False
    codeteam.sweep_landed_branches(t, {"lanes": {}}, False)
    assert backup_calls == []


def test_sweep_dry_run_reports_orphan_without_push(codeteam, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"})
    codeteam.sweep_landed_branches(backup_team(True), {"lanes": {}}, True)
    assert not any(call[3:4] == ["push"] for call in calls)
    assert messages == ["would delete landed branch worktree-a (GitHub backup)"]


def test_sweep_unlanded_local_keeps_landed_backup(codeteam, backup_sweep):
    calls, messages, _ = backup_sweep(local="a worktree-a\n", backups={"worktree-a": "b"}, unlanded_sha="a")
    codeteam.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert not any(call[3:4] in (["push"], ["branch"]) for call in calls)
    assert messages == []


def test_sweep_backup_delete_failure_reports_full_ref(codeteam, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"}, delete_failure=True)
    codeteam.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert ["git", "-C", "/fixture", "push", "-q", "origin", "--delete", "refs/backup/worktree-a"] in calls
    assert messages == ["kept worktree-a on GitHub: deleting refs/backup/worktree-a there failed (fatal: denied)"]


def test_sweep_keeps_checked_out_backup(codeteam, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"}, worktrees="branch refs/heads/worktree-a\n")
    codeteam.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert not any(call[3:4] == ["push"] for call in calls)
    assert messages == []


@pytest.fixture
def activity_workspace(tmp_path):
    git_file = tmp_path / ".git"
    git_file.write_text("gitdir: example\n")
    os.utime(git_file, (1000000000, 1000000000))
    (tmp_path / "z").mkdir()
    edited = tmp_path / "z" / "edited.txt"
    edited.write_text("edited\n")
    os.utime(edited, (2000000000, 2000000000))
    return tmp_path


def status_git(codeteam, monkeypatch, status):
    def run(argv, **kwargs):
        args = argv[3:]
        if args == ["log", "-1", "--format=%ct"]:
            return SimpleNamespace(returncode=0, stdout="1000000000\n")
        if args == ["status", "--porcelain", "--untracked-files=normal"]:
            return SimpleNamespace(returncode=0, stdout=status)
        return SimpleNamespace(returncode=1, stdout="")

    monkeypatch.setattr(codeteam, "subprocess", SimpleNamespace(run=run))
