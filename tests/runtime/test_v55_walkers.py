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


@pytest.mark.parametrize("remote_sha,unmirrored", [
    ("a", ["pin/tool"]),
    ("b", ["pin/tool", "zone/2.x/cli"]),
    (None, ["pin/tool", "zone/2.x/cli"]),
], ids=["match-local-ahead", "different", "missing"])
def test_branch_leftovers_zone_bookmarks(runtime_session, tmp_path, remote_sha, unmirrored):
    files = runtime_session.ports.files
    files.ensure_folder(tmp_path / "land")
    files.write_text(tmp_path / "land" / "landed.log",
                     '{"landed":"w1","zone":"cli","ref":"refs/heads/zone/2.x/cli","sha":"a"}\n')
    calls = []

    def run(argv, **kwargs):
        command = tuple(argv[3:])
        calls.append(command)
        outputs = {
            ("worktree", "list", "--porcelain"): "",
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"):
                "a main\nz zone/cli\np pin/tool\n",
            ("ls-remote", "--heads", "origin"): "a refs/heads/main\nq refs/heads/pin/tool\n",
            ("ls-remote", "upstream", "refs/heads/zone/2.x/cli"):
                f"{remote_sha} refs/heads/zone/2.x/cli\n" if remote_sha else "",
        }
        assert command in outputs, f"unexpected git command: {command}"
        return SimpleNamespace(returncode=0, stdout=outputs[command])

    runtime_session.ports.proc.programs["git"] = git_program(run)
    manifest = {"land": {"enabled": True, "zone_remote": "upstream"}}
    t = team(manifest, tmp_path)
    t.root = tmp_path
    result = runtime_session.branch_leftovers(t, {"lanes": {"cli": {}}})
    assert result == ([], [], unmirrored, 3, 2, 3, "")
    assert calls.count(("ls-remote", "upstream", "refs/heads/zone/2.x/cli")) == 1


def test_branch_leftovers_non_landing_mismatched_kept_heads_is_unmirrored(runtime_session, branch_git):
    calls = branch_git("a main\n", "b\trefs/heads/main\n")
    result = runtime_session.branch_leftovers(team({}, Path("/fixture")), {"lanes": {}})
    assert result[2] == ["main"]
    assert result[6] == ""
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


def test_branch_leftovers_v55_extra_remote_stale_heads(runtime_session, tmp_path, branch_git):
    branch_git(
        "",
        "a\trefs/heads/main\nb\trefs/heads/stable/1.0.x\nc\trefs/heads/pin/tool\n"
        "d\trefs/heads/zone/cli\ne\trefs/heads/integration\nf\trefs/heads/release/next\n",
    )
    manifest = {"land": {"enabled": True}, "branch_keep": ["stable/1.0.x"], "branch_allow": ["release/*"]}
    result = runtime_session.branch_leftovers(team(manifest, tmp_path), {"lanes": {"cli": {}}})
    assert result[1] == []
    assert result[4] == 6


def test_branch_leftovers_v55_checked_out_non_kept_is_not_unmirrored(runtime_session, tmp_path, branch_git):
    branch_git("a worktree-x\n", "", worktrees="branch refs/heads/worktree-x\n")
    result = runtime_session.branch_leftovers(team({"land": {"enabled": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


def test_branch_leftovers_v55_checked_out_non_kept_heads_copy_is_allowed(runtime_session, tmp_path, branch_git):
    branch_git(
        "a worktree-x\n", "a\trefs/heads/worktree-x\n",
        worktrees="worktree /x\nbranch refs/heads/worktree-x\n",
    )
    result = runtime_session.branch_leftovers(team({"land": {"enabled": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[1] == []
    assert result[2] == []


def test_branch_leftovers_non_landing_keeps_heads_results_and_git_calls(runtime_session, tmp_path, branch_git):
    calls = branch_git(
        "a main\nb integration\nc zone/cli\nd worktree-x\ne stray\n",
        "a\trefs/heads/main\nb\trefs/heads/integration\nc\trefs/heads/zone/cli\nf\trefs/heads/ghost\n",
        worktrees="branch refs/heads/worktree-x\n",
    )
    result = runtime_session.branch_leftovers(team({}, tmp_path), {"lanes": {"cli": {}}})
    assert result == (["stray", "zone/cli"], ["ghost", "zone/cli"], [], 5, 4, 3, "")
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
def github_sweep(runtime_session, monkeypatch):
    def sweep(local="", heads="", unlanded_sha=None, delete_failure=False, worktrees="", dry_run=False,
              origin_cleanup=True):
        calls, messages = [], []

        def run(argv, **kwargs):
            args = argv[3:]
            calls.append(args)
            output, rc = "", 0
            if args == ["for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"]:
                output = "base main\n" + local
            elif args == ["ls-remote", "--heads", "origin"]:
                output = heads
            elif args == ["worktree", "list", "--porcelain"]:
                output = worktrees
            elif args[:2] == ["merge-base", "--is-ancestor"]:
                rc = int(args[2] == unlanded_sha)
            elif args[:1] == ["push"]:
                rc = int(delete_failure)
            return SimpleNamespace(returncode=rc, stdout=output, stderr="fatal: denied\n")

        runtime_session.ports.proc.programs["git"] = git_program(run)
        monkeypatch.setattr("dan.runtime.output.Output.say_line", lambda session, line: messages.append(line))
        t = team({"land": {"enabled": True}}, Path("/fixture"))
        t.origin_cleanup = origin_cleanup
        count = runtime_session.sweep_landed_branches(t, {"lanes": {}}, dry_run)
        return calls, messages, count
    return sweep


LOCAL = "a worktree-a\n"
HEADS = "a\trefs/heads/worktree-a\n"
DROP_LOCAL = ["branch", "-D", "worktree-a"]
DROP_GITHUB = ["push", "-q", "origin", "--delete", "worktree-a"]


@pytest.mark.parametrize("scenario,changes,said,counted", [
    ({"local": LOCAL, "heads": HEADS}, [DROP_LOCAL, DROP_GITHUB],
     ["deleted landed branch worktree-a (here and GitHub)"], 1),
    ({"heads": HEADS}, [DROP_GITHUB], ["deleted landed branch worktree-a (GitHub)"], 1),
    ({"heads": HEADS, "dry_run": True}, [], ["would delete landed branch worktree-a (GitHub)"], 1),
    ({"local": LOCAL, "heads": "b\trefs/heads/worktree-a\n", "unlanded_sha": "a"}, [], [], 0),
    ({"heads": HEADS, "delete_failure": True}, [DROP_GITHUB],
     ["kept worktree-a on GitHub: deleting it there failed (fatal: denied)"], 0),
    ({"heads": HEADS, "worktrees": "branch refs/heads/worktree-a\n"}, [], [], 0),
    ({"local": LOCAL, "heads": HEADS, "origin_cleanup": False}, [DROP_LOCAL],
     ["deleted landed branch worktree-a (here)"], 1),
], ids=["here-and-github", "github-only", "dry-run", "unlanded-here", "delete-refused", "checked-out", "local-only"])
def test_sweep_landed_github_copies(github_sweep, scenario, changes, said, counted):
    calls, messages, count = github_sweep(**scenario)
    assert [c for c in calls if c[0] in ("push", "branch")] == changes
    assert any("origin" in c for c in calls) is scenario.get("origin_cleanup", True)
    assert not any("refs/backup" in arg for c in calls for arg in c)
    assert messages == said
    assert count == counted


def test_sweep_reads_only_branch_heads_on_github(github_sweep):
    calls, _, _ = github_sweep(heads=HEADS)
    assert [c for c in calls if c[0] == "ls-remote"] == [["ls-remote", "--heads", "origin"]]
