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
        if args == ["worktree", "list", "--porcelain"]:
            return SimpleNamespace(returncode=0, stdout="")
        return SimpleNamespace(returncode=1, stdout="")

    monkeypatch.setattr(codeteam, "subprocess", SimpleNamespace(run=run))


def test_branch_leftovers_v55_on_excludes_lane_zone_from_extra(codeteam, tmp_path, fake_branch_git):
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[0] == ["zone/stray"]


def test_branch_leftovers_v55_on_reports_unmirrored_lane_zone(codeteam, tmp_path, fake_branch_git):
    result = codeteam.branch_leftovers(team({"land": {"v55": True}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == ["zone/cli"]


def test_branch_leftovers_v55_off_lists_zone_branches_as_extra(codeteam, tmp_path, fake_branch_git):
    result = codeteam.branch_leftovers(team({"land": {"v55": False}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[0] == ["zone/cli", "zone/stray"]


def test_branch_leftovers_v55_off_does_not_report_zone_as_unmirrored(codeteam, tmp_path, fake_branch_git):
    result = codeteam.branch_leftovers(team({"land": {"v55": False}}, tmp_path), {"lanes": {"cli": {}}})
    assert result[2] == []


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


def test_last_activity_jj_on_filters_deletions_before_cap(codeteam, monkeypatch, activity_workspace):
    (activity_workspace / ".jj").mkdir()
    status = "".join(f" D a/f{i:03}.txt\n" for i in range(600)) + " M z/edited.txt\n"
    status_git(codeteam, monkeypatch, status)
    assert codeteam._last_activity(activity_workspace) == 2000000000.0


def test_last_activity_jj_off_caps_all_status_lines(codeteam, monkeypatch, activity_workspace):
    status = "".join(f" D a/f{i:03}.txt\n" for i in range(600)) + " M z/edited.txt\n"
    status_git(codeteam, monkeypatch, status)
    assert codeteam._last_activity(activity_workspace) == 1000000000.0


def test_last_activity_jj_on_keeps_d_in_filename(codeteam, monkeypatch, activity_workspace):
    (activity_workspace / ".jj").mkdir()
    edited = activity_workspace / "z" / "Dfile.txt"
    edited.write_text("edited\n")
    os.utime(edited, (2100000000, 2100000000))
    status_git(codeteam, monkeypatch, " M z/Dfile.txt\n")
    assert codeteam._last_activity(activity_workspace) == 2100000000.0
