"""Worktree trailers from real commits in a throwaway git repository."""
import os
import subprocess
import sys
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
                                reason="integration group only; run with CODETEAM_TEST_GROUP=integration")
sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "share"))
from codeteam_carried_commit_worktrees import commit_worktrees

IDENTITY = ["-c", "user.name=t", "-c", "user.email=t@example.invalid", "-c", "commit.gpgsign=false"]


def git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", "-C", str(repo), *IDENTITY, *args], check=True, capture_output=True,
                          text=True).stdout.strip()


def commit(repo: Path, name: str, message: str) -> str:
    (repo / name).write_text(name)
    git(repo, "add", name)
    git(repo, "commit", "-q", "-m", message)
    return git(repo, "rev-parse", "HEAD")


@pytest.fixture
def repo(tmp_path: Path) -> Path:
    git(tmp_path, "init", "-q", "-b", "work")
    commit(tmp_path, "base", "base\n\nWorktree: wo/base")
    git(tmp_path, "branch", "landing")
    return tmp_path


def test_only_unlanded_non_merge_commits_with_trailers_are_mapped(repo):
    first = commit(repo, "one", "one\n\nWorktree: wo/orc/r370")
    commit(repo, "no-trailer", "no trailer")
    git(repo, "checkout", "-q", "-b", "side")
    side = commit(repo, "side", "side\n\nWorktree: wo/side")
    git(repo, "checkout", "-q", "work")
    second = commit(repo, "two", "two\n\nWorktree: wo/orc/r370\nWorktree: wo/ignored")
    git(repo, "merge", "-q", "--no-ff", "side", "-m", "merge\n\nWorktree: wo/merge")
    assert commit_worktrees(str(repo), "landing") == {
        first: "wo/orc/r370", second: "wo/orc/r370", side: "wo/side"}


def test_no_tree_returns_empty():
    assert commit_worktrees(None, "landing") == {}
    assert commit_worktrees("", "landing") == {}


def test_non_repository_returns_empty(tmp_path):
    assert commit_worktrees(str(tmp_path), "landing") == {}


def test_unknown_landing_returns_empty(repo):
    commit(repo, "one", "one\n\nWorktree: wo/orc/r370")
    assert commit_worktrees(str(repo), "missing-landing") == {}
