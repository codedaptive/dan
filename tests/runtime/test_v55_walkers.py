# codechi:test zut
from argparse import Namespace
from pathlib import Path
from io import StringIO
from types import SimpleNamespace

import pytest
from branch_cases import branch_team as team
from branch_cases import git_program
from dan.runtime.api_resume.backup_sweep import cmd_backup_sweep

LANES = {"lanes": {"cli": {}, "v2": {}, "pinned": {"ref": "abc"}}}
OFF_MANIFESTS = [
    {"branch_keep": ["stable/1.0.x"]},
    {"branch_keep": ["stable/1.0.x"], "land": {}},
    {"branch_keep": ["stable/1.0.x"], "land": {"v55": False}},
    {"branch_keep": ["stable/1.0.x"], "land": {"v55": "true"}},
    {"branch_keep": ["stable/1.0.x"], "land": {"v55": 1}},
]


@pytest.mark.parametrize("manifest", OFF_MANIFESTS, ids=["absent", "missing", "false", "string", "integer"])
def test_kept_branches_v55_off_preserves_existing_set(runtime_session, tmp_path, manifest):
    assert runtime_session.kept_branches(team(manifest, tmp_path), LANES) == {
        "main", "stable/1.0.x", "exchange", "integration", "lane/cli", "lane/v2",
    }


def test_kept_branches_v55_on_keeps_zone_branches_including_pinned(runtime_session, tmp_path):
    manifest = {"branch_keep": ["stable/1.0.x"], "land": {"v55": True}}
    assert runtime_session.kept_branches(team(manifest, tmp_path), LANES) == {
        "main", "stable/1.0.x", "exchange", "integration", "lane/cli", "lane/v2",
        "zone/cli", "zone/v2", "zone/pinned", "zone/orc",
    }


def test_branch_leftovers_v55_lane_heads_never_behind(runtime_session, branch_git):
    branch_git("a lane/v2\nc lane/cli\n", "", "b refs/backup/lane/v2\nd refs/backup/lane/cli\n",
               merge_base={("merge-base", "b", "a"): "b\n", ("merge-base", "d", "c"): "d\n"})
    result = runtime_session.branch_leftovers(team({"land": {"v55": True}}, Path("/fixture")), {"lanes": {"v2": {}, "cli": {}}})
    assert result[2] == []
    assert result[6] == []


@pytest.mark.parametrize("remote,local,heads,backup,manifest,base,extra_local,expected", [
    pytest.param("/mirror", "a main\nc exchange\n", "b\trefs/heads/exchange\n",
                 "c\trefs/backup/exchange\n", {}, "main", [], [], id="backup-matches-base-has-none"),
    pytest.param("/mirror", "a main\nc exchange\n", "c\trefs/heads/exchange\n",
                 "b\trefs/backup/exchange\n", {}, "main", [], ["exchange"], id="heads-match-backup-differs"),
    pytest.param("none", "a main\nc exchange\n", "b\trefs/heads/exchange\n", "", {}, "main", [], [], id="mirror-off"),
    pytest.param("/mirror", "a candidate-1.x\n", "", "b\trefs/backup/candidate-1.x\n",
                 {"branches": {"lines": [{"develop": "develop-1.x", "candidate": "candidate-1.x"}]}},
                 "main", [], [], id="declared-line-candidate-backup-differs"),
    pytest.param("/mirror", "a candidate\n", "", "b\trefs/backup/candidate\n",
                 {"branch_keep": ["candidate"]}, "main", [], ["candidate"], id="undeclared-kept-candidate-backup-differs"),
    pytest.param("/mirror", "a main\n", "", "", {"base": "develop"}, "develop", ["main"], [],
                 id="default-main-stray"),
    pytest.param("/mirror", "a main\n", "", "b\trefs/backup/main\n",
                 {"base": "develop", "branch_keep": ["main"]}, "develop", [], ["main"],
                 id="default-main-backup-differs"),
])
def test_branch_leftovers_v54_mirror(runtime_session, branch_git, remote, local, heads, backup, manifest, base, extra_local, expected):
    calls = branch_git(local, heads, backup)
    t = team({"land": {"v55": False}, **manifest}, Path("/fixture"))
    t.base = base
    t.mirror_remote = remote
    result = runtime_session.branch_leftovers(t, {"lanes": {}})
    assert result[0] == extra_local
    assert result[2] == expected
    assert result[6] == []
    assert calls == [
        ["git", "-C", "/fixture", "remote", "get-url", "origin"],
        ["git", "-C", "/fixture", "worktree", "list", "--porcelain"],
        ["git", "-C", "/fixture", "for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"],
        ["git", "-C", "/fixture", "ls-remote", "--heads", "origin"],
        *([["git", "-C", "/fixture", "remote", "get-url", "origin"],
           ["git", "-C", "/fixture", "ls-remote", "/mirror", "refs/backup/*"]] if remote != "none" else []),
    ]


HEADS_NAMES = {"land": {"v55": True}, "branch_keep": ["stable/1.0.x"], "branch_allow": ["release/*"]}
FLAT_CANDIDATE = {"land": {"v55": True}, "branches": {"candidate": "candidate"}}
LINES = {"land": {"v55": True}, "branches": {"lines": [{"develop": "develop-1.x", "candidate": "candidate-1.x"}]}}


@pytest.mark.parametrize("branch,manifest,base,heads,expected", [
    pytest.param("main", HEADS_NAMES, "main", "a\trefs/heads/main\n", ([], [], []), id="base"),
    pytest.param("stable/1.0.x", HEADS_NAMES, "main", "a\trefs/heads/stable/1.0.x\n", ([], [], []), id="kept"),
    pytest.param("pin/tool", HEADS_NAMES, "main", "a\trefs/heads/pin/tool\n", ([], [], []), id="pin"),
    pytest.param("release/next", HEADS_NAMES, "main", "a\trefs/heads/release/next\n", ([], [], []), id="allow-glob"),
    pytest.param("candidate", FLAT_CANDIDATE, "main", "a\trefs/heads/candidate\n", ([], [], []), id="declared-candidate"),
    pytest.param("develop-1.x", LINES, "main", "a\trefs/heads/develop-1.x\n", ([], [], []), id="declared-line-develop"),
    pytest.param("candidate-1.x", LINES, "main", "a\trefs/heads/candidate-1.x\n", ([], [], []), id="declared-line-candidate"),
    pytest.param("candidate-1.x", LINES, "main", "b\trefs/heads/candidate-1.x\n", ([], [], []), id="line-candidate-heads-differ"),
    pytest.param("candidate-1.x", LINES, "main", "", ([], [], []), id="line-candidate-heads-missing"),
    pytest.param("candidate", LINES, "main", "", (["candidate"], [], []), id="undeclared-candidate"),
    pytest.param("candidate", {**LINES, "branch_keep": ["candidate"]}, "main", "b\trefs/heads/candidate\n",
                 ([], [], ["candidate"]), id="undeclared-kept-candidate-heads-differ"),
    pytest.param("main", {"base": "develop", "land": {"v55": True}, "branches": {"main": "main"}}, "develop",
                 "a\trefs/heads/main\n", ([], [], []), id="declared-flat-main"),
    pytest.param("main", {"base": "main", "land": {"v55": True}}, "main",
                 "b\trefs/heads/main\n", ([], [], []), id="default-main-is-base-heads-differ"),
    pytest.param("main", {"base": "develop-1.x", "land": {"v55": True}}, "develop-1.x",
                 "b\trefs/heads/main\n", ([], [], []), id="default-main-develop-base-heads-differ"),
    pytest.param("main", {"base": "develop-1.x", "land": {"v55": True}}, "develop-1.x",
                 "", ([], [], []), id="default-main-develop-base-stray"),
    pytest.param("develop-1.x", {"base": "develop-1.x", "land": {"v55": True}}, "develop-1.x",
                 "b\trefs/heads/develop-1.x\n", ([], [], ["develop-1.x"]), id="develop-base-not-main-exempt"),
    pytest.param("trunk", {"base": "develop", "land": {"v55": True}, "branches": {"main": "trunk"}}, "develop",
                 "b\trefs/heads/trunk\n", ([], [], []), id="declared-trunk-heads-differ"),
    pytest.param("main", {"base": "develop", "land": {"v55": True}, "branches": {"main": "trunk"}}, "develop",
                 "", (["main"], [], []), id="trunk-declared-main-stray"),
    pytest.param("main", {"base": "develop", "land": {"v55": True}, "branches": {"main": ""}}, "develop",
                 "b\trefs/heads/main\n", ([], [], []), id="blank-main-defaults"),
])
def test_branch_leftovers_v55_heads_names_use_heads(runtime_session, tmp_path, branch_git, branch, manifest, base, heads, expected):
    branch_git(f"a {branch}\n", heads)
    t = team(manifest, tmp_path)
    t.base = base
    result = runtime_session.branch_leftovers(t, {"lanes": {"cli": {}}})
    assert result[:3] == expected


def test_branch_leftovers_v55_heads_remote_equal_is_not_differs(runtime_session, tmp_path, branch_git):
    calls = branch_git("a develop-1.0\nb integration\n", "", "b\trefs/backup/integration\n", merge_base={
        ("remote", "get-url", "github"): "url",
        ("ls-remote", "--heads", "github"): "a\trefs/heads/develop-1.0\nb\trefs/heads/integration\n",
    })
    t = team({"land": {"v55": True}, "heads_remote": "github"}, tmp_path)
    t.base, t.heads_remote = "develop-1.0", "github"
    result = runtime_session.branch_leftovers(t, {"lanes": {}})
    assert result[:3] == ([], [], [])
    assert ["git", "-C", str(tmp_path), "ls-remote", "--heads", "github"] in calls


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
    t = team({"base": base, "land": {"v55": True}, "branches": {"main": "main", "candidate": "candidate"}}, tmp_path)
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
    manifest = {"land": {"v55": True}, "branch_keep": ["stable/1.0.x"], "branch_allow": ["release/*"]}
    result = runtime_session.branch_leftovers(team(manifest, tmp_path), {"lanes": {"cli": {}}})
    assert result[1] == ["refs/backup/backup-only"]
    assert result[4] == 6


def test_branch_leftovers_v55_checked_out_non_kept_is_not_unmirrored(runtime_session, tmp_path, branch_git):
    branch_git("a worktree-x\n", "", worktrees="branch refs/heads/worktree-x\n")
    result = runtime_session.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


def test_branch_leftovers_v55_checked_out_non_kept_heads_copy_is_extra_remote(runtime_session, tmp_path, branch_git):
    branch_git(
        "a worktree-x\n", "a\trefs/heads/worktree-x\n",
        worktrees="worktree /x\nbranch refs/heads/worktree-x\n",
    )
    result = runtime_session.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[1] == ["worktree-x"]
    assert result[2] == []


def test_branch_leftovers_v54_keeps_heads_results_and_git_calls(runtime_session, tmp_path, branch_git):
    calls = branch_git(
        "a main\nb integration\nc zone/cli\nd worktree-x\ne stray\n",
        "a\trefs/heads/main\nb\trefs/heads/integration\nc\trefs/heads/zone/cli\nf\trefs/heads/ghost\n",
        "a\trefs/backup/main\nb\trefs/backup/integration\n",
        worktrees="branch refs/heads/worktree-x\n",
    )
    result = runtime_session.branch_leftovers(team({"land": {"v55": False}}, tmp_path), {"lanes": {"cli": {}}})
    assert result == (["stray"], ["ghost"], [], 5, 4, 3, [], [])
    assert calls == [
        ["git", "-C", str(tmp_path), "remote", "get-url", "origin"],
        ["git", "-C", str(tmp_path), "worktree", "list", "--porcelain"],
        ["git", "-C", str(tmp_path), "for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"],
        ["git", "-C", str(tmp_path), "ls-remote", "--heads", "origin"],
        ["git", "-C", str(tmp_path), "remote", "get-url", "origin"],
        ["git", "-C", str(tmp_path), "ls-remote", "/mirror", "refs/backup/*"],
    ]


@pytest.fixture
def fake_sweep_git(runtime_session, monkeypatch):
    def run(argv, **kwargs):
        args = argv[3:]
        if args == ["remote", "get-url", "origin"]:
            return SimpleNamespace(returncode=0, stdout="")
        if args == ["ls-remote", "--heads", "origin"]:
            return SimpleNamespace(returncode=0, stdout=(
                "g\trefs/heads/zone/1.x/cli\nh\trefs/heads/zone-replay/gitio/bc8e7d632\ni\trefs/heads/checkpoint/a\n"
            ))
        if args == ["ls-remote", "/mirror", "refs/backup/*"]:
            return SimpleNamespace(returncode=0, stdout=(
                "g\trefs/backup/zone/1.x/cli\nh\trefs/backup/zone-replay/gitio/bc8e7d632\ni\trefs/backup/checkpoint/a\n"
            ))
        if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
            return SimpleNamespace(returncode=0, stdout=(
                "a main\nb exchange\nc integration\nd lane/cli\ne zone/cli\nf worktree-x\n"
                "g zone/1.x/cli\nh zone-replay/gitio/bc8e7d632\ni checkpoint/a\n"
            ))
        if args == ["for-each-ref", "--merged=zone/cli", "--format=%(refname:short)", "refs/heads"]:
            return SimpleNamespace(returncode=0, stdout=(
                "worktree-x\nzone/1.x/cli\nzone-replay/gitio/bc8e7d632\ncheckpoint/a\n"
            ))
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
        team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}}, dry_run=True,
    )
    assert count == 1
    assert messages == ["would delete landed branch worktree-x (here)"]


def test_sweep_landed_branches_v55_off_ignores_branch_merged_into_zone(runtime_session, tmp_path, fake_sweep_git, monkeypatch):
    messages = []
    monkeypatch.setattr("dan.runtime.output.Output.say_line", lambda session, line: messages.append(line))
    count = runtime_session.sweep_landed_branches(
        team({"land": {"v55": False}}, tmp_path), {"lanes": {"cli": {}}}, dry_run=True,
    )
    assert count == 0
    assert messages == []


@pytest.fixture
def backup_sweep(runtime_session, monkeypatch):
    def install(local="", backups=None, landed=True, delete_failure=False, worktrees="", unlanded_sha=None,
                heads="", heads_error="", archive_push_failure=False,
                heads_remote="https://user:tok@host/o/r.git"):
        calls, messages, backup_calls = [], StringIO(), []

        def run(argv, **kwargs):
            calls.append(argv)
            args = argv[3:]
            output = ""
            rc = 0
            if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
                output = "base main\n" + local
            elif args == ["worktree", "list", "--porcelain"]:
                output = worktrees
            elif args[:2] == ["ls-remote", "--heads"]:
                output = heads
                rc = int(bool(heads_error))
            elif len(args) == 3 and args[0] == "ls-remote" and args[2] == "refs/backup/*":
                backup_calls.append(argv)
                output = "".join(f"{sha} refs/backup/{branch}\n" for branch, sha in (backups or {}).items())
            elif args[:2] == ["merge-base", "--is-ancestor"]:
                rc = 0 if landed and args[2] != unlanded_sha else 1
            elif args[:4] == ["push", "-q", "/mirror", "--delete"] and delete_failure:
                rc = 1
            elif args == ["push", "-q", heads_remote,
                          "refs/archive/wo/x:refs/archive/wo/x"] and archive_push_failure:
                rc = 1
            return SimpleNamespace(returncode=rc, stdout=output,
                                   stderr=heads_error if args[:2] == ["ls-remote", "--heads"] else "fatal: denied\n")

        runtime_session.ports.proc.programs["git"] = git_program(run)
        runtime_session.ports.stdout = lambda: messages
        return calls, messages, backup_calls
    return install


def backup_team(v55):
    t = team({"land": {"v55": v55}}, Path("/fixture"))
    t.mirror_remote = "/mirror"
    return t


@pytest.mark.parametrize("remote,local,heads,heads_error,dry_run,expected", [
    pytest.param("https://user:tok@host/o/r.git", "", "", "fatal: unable to access 'https://user:tok@host/o/r.git/': denied", True,
                 ["  WARN: https://host/o/r.git branches not read (fatal: unable to access 'https://host/o/r.git/': denied); none deleted there"], id="heads-error"),
    pytest.param("https://user:tok@host/o/r.git", "a worktree-a\n", "a\trefs/heads/worktree-a\n", "", True,
                 ["  would delete landed branch worktree-a (here and https://host/o/r.git)"], id="dry-run"),
    pytest.param("https://user:tok@host/o/r.git", "", "b\trefs/heads/wo/cli/x\n", "", False,
                 ["  kept wo/cli/x on https://host/o/r.git: pushing refs/archive/wo/x there failed"], id="retired"),
    pytest.param("https://host/o/r.git", "", "b\trefs/heads/wo/cli/x\n", "", False,
                 ["  kept wo/cli/x on https://host/o/r.git: pushing refs/archive/wo/x there failed"], id="retired-clean"),
])
def test_sweep_landed_branches_credentials(runtime_session, backup_sweep, tmp_path, remote, local, heads, heads_error, dry_run, expected):
    calls, messages, _ = backup_sweep(local=local, heads=heads, heads_error=heads_error,
                                      archive_push_failure=not dry_run, heads_remote=remote)
    t = backup_team(True)
    t.m["land"]["enabled"] = True
    t.root = tmp_path
    runtime_session.ports.files.ensure_folder(tmp_path / "land" / "wo")
    runtime_session.ports.files.write_text(tmp_path / "land" / "wo" / "x.retired.json", '{}')
    t.heads_remote = remote
    t.mirror_remote = "none"
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, dry_run)
    lines = messages.getvalue().splitlines()
    assert lines == expected
    assert all("tok" not in line for line in lines)
    assert ["git", "-C", "/fixture", "ls-remote", "--heads", remote] in calls
    if not dry_run:
        assert ["git", "-C", "/fixture", "push", "-q", remote,
                "refs/archive/wo/x:refs/archive/wo/x"] in calls


@pytest.mark.parametrize("remote,switched", [
    pytest.param("/mirror", False, id="unswitched-path"),
    pytest.param("mirror", False, id="unswitched-name"),
    pytest.param("/mirror", True, id="switched-local-backup"),
])
def test_sweep_deletes_landed_local_and_backup(runtime_session, backup_sweep, remote, switched):
    calls, messages, _ = backup_sweep(local="a worktree-a\n", backups={"worktree-a": "a"},
                                      heads="a\trefs/heads/worktree-a\n" if switched else "")
    t = backup_team(True)
    t.mirror_remote = remote
    if switched:
        t.m["v2"] = {"save_push": True}
        runtime_session.ports.git.init(str(t.repo))
        runtime_session.ports.git.set_config(str(t.repo), "remote.origin.url", "https://host/o/r.git")
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, False)
    assert ["git", "-C", "/fixture", "branch", "-D", "worktree-a"] in calls
    if switched:
        assert not any(call[3:4] == ["push"] for call in calls)
        lines = messages.getvalue().splitlines()
        assert len(lines) == 1
        assert "worktree-a" in lines[0]
        assert "(here)" in lines[0]
    else:
        assert ["git", "-C", "/fixture", "push", "-q", remote, "--delete", "refs/backup/worktree-a"] in calls
        assert [line.strip() for line in messages.getvalue().splitlines()] == ["deleted landed branch worktree-a (here and backup mirror)"]


@pytest.mark.parametrize("switched", [
    pytest.param(False, id="unswitched-orphan-backup"),
    pytest.param(True, id="switched-orphan-backup"),
])
def test_sweep_deletes_landed_orphan_backup_by_full_ref(runtime_session, backup_sweep, switched):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"})
    t = backup_team(True)
    if switched:
        t.m["v2"] = {"save_push": True}
        runtime_session.ports.git.init(str(t.repo))
        runtime_session.ports.git.set_config(str(t.repo), "remote.origin.url", "https://host/o/r.git")
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, False)
    if switched:
        assert not any(call[3:4] == ["push"] for call in calls)
        assert not messages.getvalue().strip()
    else:
        assert ["git", "-C", "/fixture", "push", "-q", "/mirror", "--delete", "refs/backup/worktree-a"] in calls
        assert [line.strip() for line in messages.getvalue().splitlines()] == ["deleted landed branch worktree-a (backup mirror)"]


@pytest.mark.parametrize("backups,unlanded_sha,dry_run,delete,expected_messages", [
    ({"branches/lane/a": "a"}, None, False, True,
     ["deleted landed branch branches/lane/a (backup mirror)"]),
    ({"branches/lane/a": "a", "branches/lane/b": "b"}, "b", False, True,
     ["deleted landed branch branches/lane/a (backup mirror)"]),
    ({"branches/lane/a": "a"}, None, True, False,
     ["would delete landed branch branches/lane/a (backup mirror)"]),
], ids=["landed", "unlanded", "dry-run"])
def test_sweep_landed_legacy_branch_backups(runtime_session, backup_sweep, backups, unlanded_sha, dry_run,
                                             delete, expected_messages):
    calls, messages, _ = backup_sweep(backups=backups, unlanded_sha=unlanded_sha)
    runtime_session.sweep_landed_branches(backup_team(True), {"lanes": {}}, dry_run)
    assert [line.strip() for line in messages.getvalue().splitlines()] == expected_messages
    assert [call for call in calls if call[3:4] == ["push"]] == (
        [["git", "-C", "/fixture", "push", "-q", "/mirror", "--delete", "refs/backup/branches/lane/a"]]
        if delete else []
    )


def test_sweep_calls_backup_reader_when_backup_enabled_and_origin_exists(runtime_session, backup_sweep):
    _, _, backup_calls = backup_sweep()
    t = backup_team(True)
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, False)
    assert backup_calls == [["git", "-C", "/fixture", "ls-remote", "/mirror", "refs/backup/*"]]


def test_sweep_does_not_call_backup_reader_when_backup_disabled(runtime_session, backup_sweep):
    _, _, backup_calls = backup_sweep()
    t = backup_team(True)
    t.mirror_remote = "none"
    runtime_session.sweep_landed_branches(t, {"lanes": {}}, False)
    assert backup_calls == []


def test_sweep_dry_run_reports_orphan_without_push(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"})
    runtime_session.sweep_landed_branches(backup_team(True), {"lanes": {}}, True)
    assert not any(call[3:4] == ["push"] for call in calls)
    assert [line.strip() for line in messages.getvalue().splitlines()] == ["would delete landed branch worktree-a (backup mirror)"]


def test_sweep_unlanded_local_keeps_landed_backup(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(local="a worktree-a\n", backups={"worktree-a": "b"}, unlanded_sha="a")
    runtime_session.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert not any(call[3:4] in (["push"], ["branch"]) for call in calls)
    assert [line.strip() for line in messages.getvalue().splitlines()] == []


def test_sweep_backup_delete_failure_reports_full_ref(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"}, delete_failure=True)
    runtime_session.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert ["git", "-C", "/fixture", "push", "-q", "/mirror", "--delete", "refs/backup/worktree-a"] in calls
    assert [line.strip() for line in messages.getvalue().splitlines()] == ["kept worktree-a on backup mirror: deleting refs/backup/worktree-a there failed (fatal: denied)"]


def test_sweep_keeps_checked_out_backup(runtime_session, backup_sweep):
    calls, messages, _ = backup_sweep(backups={"worktree-a": "a"}, worktrees="branch refs/heads/worktree-a\n")
    runtime_session.sweep_landed_branches(backup_team(True), {"lanes": {}}, False)
    assert not any(call[3:4] == ["push"] for call in calls)
    assert [line.strip() for line in messages.getvalue().splitlines()] == []


@pytest.mark.parametrize("case,token,remote", [
    pytest.param("listing", "Cannot list backups", "https://user:s3cr3t@host/o/r.git", id="listing-credentials"),
    pytest.param("relist", "could not re-list origin", "https://user:s3cr3t@host/o/r.git", id="delete-relist-credentials"),
    pytest.param("delete", "deleting it failed", "https://user:s3cr3t@host/o/r.git", id="delete-failure-credentials"),
    pytest.param("listing", "Cannot list backups", "https://host/o/r.git", id="listing-clean"),
])
def test_backup_sweep_errors_redact_credentials(runtime_session, case, token, remote):
    messages = StringIO()
    origin_reads = []
    ref = "aaa refs/backup/ordinary\n"

    def run(argv, **kwargs):
        args = argv[3:]
        if args[:2] == ["remote", "get-url"]:
            return SimpleNamespace(returncode=0, stdout="/public/team.git", stderr="")
        if args[0] == "push":
            return SimpleNamespace(returncode=1, stdout="", stderr=f"fatal: unable to access '{remote}/': denied")
        if args[0] == "ls-remote":
            if args[1] == "origin":
                origin_reads.append(1)
                if case == "relist" and len(origin_reads) == 2:
                    return SimpleNamespace(returncode=1, stdout="", stderr="fatal: offline")
            if case == "listing" and args[1] == remote:
                return SimpleNamespace(returncode=1, stdout="", stderr=f"fatal: unable to access '{remote}/': denied")
            return SimpleNamespace(returncode=0, stdout=ref, stderr="")
        raise AssertionError(args)

    runtime_session.ports.proc.programs["git"] = git_program(run)
    runtime_session.ports.stdout = lambda: messages
    t = team({}, Path("/fixture"))
    t.mirror_remote = remote if case == "listing" else "/mirror"
    with pytest.raises(SystemExit):
        cmd_backup_sweep(runtime_session, t, Namespace(dry_run=case == "listing"))
    assert token in messages.getvalue()
    if case == "listing":
        assert messages.getvalue().splitlines() == [
            "  WARN: Cannot list backups on https://host/o/r.git: fatal: unable to access 'https://host/o/r.git/': denied"
        ]
    assert "s3cr3t" not in messages.getvalue()
    assert "https://host/o/r.git" in messages.getvalue()


@pytest.mark.parametrize("mirror,expected", [
    pytest.param("/mirror", ["  would copy refs/backup/ordinary to /mirror, then delete it from origin",
                             "  would copy refs/backup/zone/1.x/cli to /mirror; kept on origin"], id="mirror"),
    pytest.param(None, ["  the private mirror does not exist yet",
                        "  would copy refs/backup/ordinary to the private mirror, then delete it from origin",
                        "  would copy refs/backup/zone/1.x/cli to the private mirror; kept on origin"], id="no-mirror"),
    pytest.param("https://user:tok@host/o/r.git",
                 ["  kept refs/backup/ordinary on origin: differs in https://host/o/r.git",
                  "  would copy refs/backup/zone/1.x/cli to https://host/o/r.git; kept on origin"], id="credentials"),
])
def test_backup_sweep_preview(runtime_session, mirror, expected):
    messages = StringIO()
    outputs = {
        ("remote", "get-url", "origin"): "url\n",
        ("ls-remote", "origin", "refs/backup/*"): "aaa\trefs/backup/zone/1.x/cli\nbbb\trefs/backup/ordinary\n",
        ("ls-remote", "/mirror", "refs/backup/*"): "",
        ("ls-remote", "https://user:tok@host/o/r.git", "refs/backup/*"): "ccc\trefs/backup/ordinary\n",
    }
    runtime_session.ports.proc.programs["git"] = git_program(
        lambda argv, **kwargs: SimpleNamespace(returncode=0, stdout=outputs[tuple(argv[3:])]))
    runtime_session.ports.stdout = lambda: messages
    t = team({}, Path("/absent"))
    t.mirror_remote = mirror
    cmd_backup_sweep(runtime_session, t, Namespace(dry_run=True))
    assert messages.getvalue().splitlines() == expected
