# codechi:test zut
from branch_cases import git_program

"""Check kept branches and branch leftovers, with git calls faked."""

from pathlib import Path
from types import SimpleNamespace

import pytest


class FakeTeam:
    def __init__(self, manifest, *, lab=False):
        self.base = "main"
        self.exchange = "exchange"
        self.integration = "integration"
        self.lab = lab
        self.prefix = "lane/"
        self.product = "product"
        self.m = manifest
        self.repo = Path("/fake/repo")
        self.home = Path("/fake/team")
        self.mirror_remote = "/mirror"


LANES = {"lanes": {"cli": {}, "docs": {}, "external": {"ref": "other/main"}}}


@pytest.mark.parametrize("manifest,lab,expected", [
    ({"branch_keep": ["stable/1"], "land": {"enabled": True}}, False,
     {"main", "stable/1", "exchange", "integration", "lane/cli", "lane/docs", "landing",
      "zone/cli", "zone/docs", "zone/external", "zone/orc"}),
    ({"branch_keep": ["stable/1"], "land": {"enabled": True, "landing": "land/main"}}, False,
     {"main", "stable/1", "exchange", "integration", "lane/cli", "lane/docs", "land/main",
      "zone/cli", "zone/docs", "zone/external", "zone/orc"}),
    ({"branch_keep": ["stable/1"], "land": {"enabled": True, "landing": "land/main"}}, True,
     {"main", "stable/1", "lane/cli", "lane/docs", "zone/cli", "zone/docs", "zone/external", "zone/orc"}),
    ({"branch_keep": ["stable/1"]}, False,
     {"main", "stable/1", "exchange", "integration", "lane/cli", "lane/docs"}),
    ({"branch_keep": ["stable/1"], "land": {"enabled": False, "landing": "land/main"}}, False,
     {"main", "stable/1", "exchange", "integration", "lane/cli", "lane/docs"}),
], ids=["default-landing", "custom-landing", "lab", "no-land", "disabled-landing"])
def test_kept_branches(runtime_session, manifest, lab, expected):
    assert runtime_session.kept_branches(FakeTeam(manifest, lab=lab), LANES) == expected


@pytest.mark.parametrize("extra_index", [0, 1], ids=["local", "remote"])
def test_branch_leftovers_excludes_landing_but_reports_stray(runtime_session, monkeypatch, extra_index):
    team = FakeTeam({"land": {"enabled": True, "landing": "land/main"}})

    def fake_run(args, *, capture_output, text):
        assert args[:3] == ["git", "-C", "/fake/repo"]
        assert capture_output is True and text is True
        outputs = {
            ("worktree", "list", "--porcelain"): "worktree /fake/repo\nbranch refs/heads/main\n",
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"):
                "aaa main\nbbb land/main\nccc scratch/x\n",
            ("ls-remote", "--heads", "origin"):
                "aaa\trefs/heads/main\nbbb\trefs/heads/land/main\nccc\trefs/heads/scratch/x\n",
            ("remote", "get-url", "origin"): "url\n",
            ("ls-remote", "/mirror", "refs/backup/*"):
                "aaa\trefs/backup/main\nbbb\trefs/backup/land/main\n",
        }
        command = tuple(args[3:])
        if command not in outputs:
            pytest.fail(f"unexpected git command: {command}")
        return SimpleNamespace(returncode=0, stdout=outputs[command])

    runtime_session.ports.proc.programs["git"] = git_program(fake_run)

    result = runtime_session.branch_leftovers(team, LANES)
    assert result[extra_index] == ["scratch/x"]


@pytest.mark.parametrize("v55", [False, True], ids=["v54", "v55"])
@pytest.mark.parametrize("branch", ["zone/cli", "zone/1.x/cli", "zone-replay/1.x/cli/base", "zone-replay/gitio/bc8e7d632",
                                    "checkpoint/a"],
                         ids=["zone", "versioned-zone", "zone-replay", "wuji-replay", "checkpoint"])
@pytest.mark.parametrize("location", ["local", "github", "orphan-backup", "github-matching", "github-differs"])
def test_branch_leftovers_excludes_zone_heads(runtime_session, tmp_path, v55, branch, location):
    team = FakeTeam({"land": {"v55": v55}})
    team.repo = tmp_path

    def fake_run(args, *, capture_output, text):
        outputs = {
            ("worktree", "list", "--porcelain"): f"worktree {tmp_path}\n",
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"):
                "aaa main\nddd scratch/x\n" + (f"bbb {branch}\n" if location == "local" else ""),
            ("ls-remote", "--heads", "origin"):
                "aaa\trefs/heads/main\nddd\trefs/heads/scratch/x\n"
                + (f"bbb\trefs/heads/{branch}\n" if location.startswith("github") else ""),
            ("remote", "get-url", "origin"): "url\n",
            ("ls-remote", "/mirror", "refs/backup/*"):
                {"orphan-backup": f"bbb\trefs/backup/{branch}\n", "github-matching": f"bbb\trefs/backup/{branch}\n",
                 "github-differs": f"eee\trefs/backup/{branch}\n"}.get(location, ""),
        }
        return SimpleNamespace(returncode=0, stdout=outputs[tuple(args[3:])])

    runtime_session.ports.proc.programs["git"] = git_program(fake_run)

    here, github, unmirrored, _, _, _, behind, _ = runtime_session.branch_leftovers(team, LANES)
    assert here == ["scratch/x"]
    assert github == ["scratch/x"]
    assert unmirrored == []
    assert behind == []


@pytest.mark.parametrize("v55,branch,copy,record,unmirrored,behind", [
    pytest.param(True, "zone/cli", None, True, ["zone/cli"], [], id="zone-no-copy"),
    pytest.param(True, "zone/1.x/cli", None, True, ["zone/1.x/cli"], [], id="versioned-zone-no-copy"),
    pytest.param(True, "zone/cli", "bbb", True, [], [], id="zone-copy"),
    pytest.param(True, "zone/cli", "ccc", True, [], [], id="zone-rewritten-copy"),
    pytest.param(True, "zone/cli", None, False, [], [], id="zone-no-record"),
    pytest.param(True, "zone-replay/1.x/cli/base", None, True, ["zone-replay/1.x/cli/base"], [], id="zone-replay-no-copy"),
    pytest.param(True, "checkpoint/a", None, True, ["checkpoint/a"], [], id="checkpoint-no-copy"),
    pytest.param(False, "zone/cli", None, True, [], [], id="v54-silent"),
    pytest.param(True, "integration", "ccc", True, [], [], id="integration-ancestor"),
    pytest.param(True, "integration", None, True, ["integration"], [], id="integration-no-copy"),
    pytest.param(True, "integration", None, False, [], [], id="integration-no-record"),
])
def test_branch_leftovers_lists_unmirrored_zone_heads(
    runtime_session, tmp_path, v55, branch, copy, record, unmirrored, behind
):
    team = FakeTeam({"land": {"v55": v55}})
    team.repo = tmp_path
    if record:
        path = team.home / "v2" / "mirror-success.json"
        runtime_session.ports.files.ensure_folder(path.parent)
        runtime_session.ports.files.write_text(path, '{"started": 1.0, "succeeded": 2.0}')

    def fake_run(args, *, capture_output, text):
        outputs = {
            ("worktree", "list", "--porcelain"): f"worktree {tmp_path}\n",
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"):
                f"aaa main\nddd scratch/x\nbbb {branch}\n",
            ("ls-remote", "--heads", "origin"):
                "aaa\trefs/heads/main\nddd\trefs/heads/scratch/x\n",
            ("remote", "get-url", "origin"): "url\n",
            ("ls-remote", "/mirror", "refs/backup/*"):
                f"{copy}\trefs/backup/{branch}\n" if copy else "",
            ("merge-base", "ccc", "bbb"): "ccc\n",
        }
        return SimpleNamespace(returncode=0, stdout=outputs[tuple(args[3:])])

    runtime_session.ports.proc.programs["git"] = git_program(fake_run)

    result = runtime_session.branch_leftovers(team, LANES)
    assert result[2] == unmirrored
    assert result[6] == behind


@pytest.mark.parametrize("v55,copy,record,unmirrored,behind", [
    pytest.param(True, "ccc", True, [], [], id="v55-rewritten-copy"),
    pytest.param(False, None, True, ["integration"], [], id="v54-no-copy-success"),
    pytest.param(False, None, False, [], [], id="v54-no-copy-no-record"),
    pytest.param(False, "ccc", True, [], [], id="v54-rewritten-copy"),
])
def test_branch_leftovers_lists_unmirrored_integration(
    runtime_session, tmp_path, v55, copy, record, unmirrored, behind
):
    manifest = {"land": {"v55": v55}}
    if not v55:
        manifest["branch_allow"] = ["integration"]
    team = FakeTeam(manifest)
    team.repo = tmp_path
    if record:
        path = team.home / "v2" / "mirror-success.json"
        runtime_session.ports.files.ensure_folder(path.parent)
        runtime_session.ports.files.write_text(path, '{"started": 1.0, "succeeded": 2.0}')

    def fake_run(args, *, capture_output, text):
        outputs = {
            ("worktree", "list", "--porcelain"): f"worktree {tmp_path}\n",
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"):
                "aaa main\nbbb integration\n",
            ("ls-remote", "--heads", "origin"):
                "aaa\trefs/heads/main\nbbb\trefs/heads/integration\n",
            ("remote", "get-url", "origin"): "url\n",
            ("ls-remote", "/mirror", "refs/backup/*"):
                f"{copy}\trefs/backup/integration\n" if copy else "",
            ("merge-base", "ccc", "bbb"): "ddd\n",
        }
        return SimpleNamespace(returncode=0, stdout=outputs[tuple(args[3:])])

    runtime_session.ports.proc.programs["git"] = git_program(fake_run)

    here, remote, actual_unmirrored, _, _, _, actual_behind, _ = runtime_session.branch_leftovers(team, LANES)
    assert here == []
    assert remote == []
    assert actual_unmirrored == unmirrored
    assert actual_behind == behind


@pytest.mark.parametrize("mirror_remote,worktrees,save_push,unmirrored", [
    pytest.param("none", "", False, [], id="mirror-none"),
    pytest.param("origin", "", False, ["integration", "zone/cli"], id="refused-mirror"),
    pytest.param("origin", "\nworktree {tmp_path}/lane\nbranch refs/heads/lane/cli\n", False,
                 ["integration", "zone/cli"], id="checked-out-lane-not-unmirrored"),
    pytest.param("/mirror", "", True, [], id="save-push"),
])
def test_branch_leftovers_unmirrored_with_backups_off(runtime_session, tmp_path, mirror_remote, worktrees, save_push, unmirrored):
    team = FakeTeam({"land": {"v55": True}})
    team.repo = tmp_path
    team.mirror_remote = mirror_remote
    team.m["mirror_remote"] = mirror_remote
    if save_push:
        team.m["v2"] = {"save_push": True}
        runtime_session.ports.git.init(str(team.repo))
        runtime_session.ports.git.set_config(str(team.repo), "remote.origin.url", "https://host/o/r.git")
    path = team.home / "v2" / "mirror-success.json"
    runtime_session.ports.files.ensure_folder(path.parent)
    runtime_session.ports.files.write_text(path, '{"started": 1.0, "succeeded": 2.0}')

    def fake_run(args, *, capture_output, text):
        outputs = {
            ("worktree", "list", "--porcelain"): f"worktree {tmp_path}\n" + worktrees.format(tmp_path=tmp_path),
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"):
                "aaa main\nbbb integration\nccc zone/cli\nddd lane/cli\n",
            ("ls-remote", "--heads", "origin"): "aaa\trefs/heads/main\n",
            ("ls-remote", "/mirror", "refs/backup/*"): "",
            ("remote", "get-url", "origin"): "url\n",
        }
        return SimpleNamespace(returncode=0, stdout=outputs[tuple(args[3:])])

    runtime_session.ports.proc.programs["git"] = git_program(fake_run)

    result = runtime_session.branch_leftovers(team, LANES)
    assert result[2] == unmirrored
    assert result[6] == []


def test_branch_leftovers_counts_what_detached_wo_branches_gives_as_checked_out(runtime_session, monkeypatch, tmp_path):
    team = FakeTeam({"land": {"enabled": True}})
    team.root = tmp_path
    porcelain = ["worktree /fake/repo", "branch refs/heads/main", f"worktree {tmp_path}/wo/z/w1", "HEAD aaa", "detached"]
    calls = []
    monkeypatch.setattr("dan.runtime.api_resume.branches.detached_wo_branches",
                        lambda files, wo_dir, lines: calls.append((wo_dir, list(lines))) or {"wo/z/w1"})

    def fake_run(args, *, capture_output, text):
        outputs = {
            ("worktree", "list", "--porcelain"): "\n".join(porcelain) + "\n",
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"):
                "aaa main\nbbb wo/z/w1\nccc wo/z/w2\n",
            ("ls-remote", "--heads", "origin"): "aaa\trefs/heads/main\nbbb\trefs/heads/wo/z/w1\n",
            ("remote", "get-url", "origin"): "url\n",
            ("ls-remote", "/mirror", "refs/backup/*"): "aaa\trefs/backup/main\n",
        }
        return SimpleNamespace(returncode=0, stdout=outputs[tuple(args[3:])])

    runtime_session.ports.proc.programs["git"] = git_program(fake_run)

    here, github, unmirrored, *_ = runtime_session.branch_leftovers(team, LANES)
    assert calls == [(tmp_path / "land" / "wo", porcelain)]
    assert here == []
    assert github == []
    assert "wo/z/w1" not in unmirrored
    assert "wo/z/w2" in unmirrored
