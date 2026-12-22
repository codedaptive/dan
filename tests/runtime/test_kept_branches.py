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
        self.mirror_remote = "/mirror"


LANES = {"lanes": {"cli": {}, "docs": {}, "external": {"ref": "other/main"}}}


@pytest.mark.parametrize("manifest,lab,expected", [
    ({"branch_keep": ["stable/1"], "land": {"enabled": True, "v55": False}}, False,
     {"main", "stable/1", "exchange", "integration", "lane/cli", "lane/docs", "landing"}),
    ({"branch_keep": ["stable/1"], "land": {"enabled": True, "v55": False, "landing": "land/main"}}, False,
     {"main", "stable/1", "exchange", "integration", "lane/cli", "lane/docs", "land/main"}),
    ({"branch_keep": ["stable/1"], "land": {"enabled": True, "v55": False, "landing": "land/main"}}, True,
     {"main", "stable/1", "lane/cli", "lane/docs"}),
    ({"branch_keep": ["stable/1"]}, False,
     {"main", "stable/1", "exchange", "integration", "lane/cli", "lane/docs"}),
    ({"branch_keep": ["stable/1"], "land": {"enabled": False, "landing": "land/main"}}, False,
     {"main", "stable/1", "exchange", "integration", "lane/cli", "lane/docs"}),
], ids=["default-landing", "custom-landing", "lab", "no-land", "disabled-landing"])
def test_kept_branches(runtime_session, manifest, lab, expected):
    assert runtime_session.kept_branches(FakeTeam(manifest, lab=lab), LANES) == expected


@pytest.mark.parametrize("extra_index", [0, 1], ids=["local", "remote"])
def test_branch_leftovers_excludes_landing_but_reports_stray(runtime_session, monkeypatch, extra_index):
    team = FakeTeam({"land": {"enabled": True, "v55": False, "landing": "land/main"}})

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


@pytest.mark.parametrize("v55,expected_unmirrored", [(True, []), (False, [])], ids=["v55", "v54"])
def test_branch_leftovers_leaves_a_v55_teams_zone_branches_here_and_reports_them_on_github(runtime_session, monkeypatch,
                                                                                           tmp_path, v55, expected_unmirrored):
    team = FakeTeam({"land": {"enabled": True, "v55": v55}})
    team.repo = tmp_path

    def fake_run(args, *, capture_output, text):
        outputs = {
            ("worktree", "list", "--porcelain"): f"worktree {tmp_path}\n",
            ("for-each-ref", "--format=%(objectname) %(refname:short)", "refs/heads"):
                "aaa main\nbbb zone/gitio\nccc zone/orc\nddd scratch/x\n",
            ("ls-remote", "--heads", "origin"): "aaa\trefs/heads/main\nbbb\trefs/heads/zone/gitio\n",
            ("remote", "get-url", "origin"): "url\n",
            ("ls-remote", "/mirror", "refs/backup/*"): "ccc\trefs/backup/zone/orc\n",
        }
        return SimpleNamespace(returncode=0, stdout=outputs[tuple(args[3:])])

    runtime_session.ports.proc.programs["git"] = git_program(fake_run)

    here, github, unmirrored, *_ = runtime_session.branch_leftovers(team, LANES)
    assert here == (["scratch/x"] if v55 else ["scratch/x", "zone/gitio", "zone/orc"])
    assert github == ["zone/gitio"]
    assert unmirrored == expected_unmirrored



def test_branch_leftovers_counts_what_detached_wo_branches_gives_as_checked_out(runtime_session, monkeypatch, tmp_path):
    # Orc-Tessera #4346, D482: branch_leftovers hands the team's land/wo folder and git's worktree lines to
    # detached_wo_branches (faked here; dan.runtime.detached has its own tests, and
    # tests/integration/test_kept_branches_detached.py runs the two together) and counts what it gives as checked out.
    team = FakeTeam({"land": {"enabled": True, "v55": False}})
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
    assert here == ["wo/z/w2"]
    assert github == []
    assert "wo/z/w1" not in unmirrored
