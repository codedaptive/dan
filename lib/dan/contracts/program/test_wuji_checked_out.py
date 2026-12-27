"""Check out the base branch in real and in-memory Wuji repositories."""
import pytest

from dan.contracts.program.repo import git
from dan.fakes.wuji import FakeWuji


@pytest.fixture
def base_checked_out(approved, tmp_path):
    (w, repo, _), _ = approved

    def attach(case):
        path = tmp_path / "base-worktree" if case == "linked" else repo
        if isinstance(w, FakeWuji):
            if w.git is None:
                pytest.skip("memory: no branch model")
            w.git.checkout(str(repo), "main", detached=case == "linked")
            if case == "linked":
                w.git.add_worktree(str(repo), str(path), "main")
            return path, lambda: w.git.resolve(repo, "main"), False
        if case == "linked":
            git(repo, "switch", "--detach")
            git(repo, "worktree", "add", str(path), "main")
        else:
            git(repo, "switch", "main")
        return path, lambda: git(repo, "rev-parse", "main"), True

    return attach
