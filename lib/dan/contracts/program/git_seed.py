"""One Git template per pytest session, whichever CLI contracts are collected."""
import pytest

from dan.contracts.program.repo import executable, git, isolate


@pytest.fixture(scope="session")
def git_seed(tmp_path_factory):
    executable("git")
    base = tmp_path_factory.mktemp("git-seed")
    repo = base / "repo"
    with pytest.MonkeyPatch.context() as patch:
        isolate(base, patch)
        git(base, "init", "--template=", "-q", "-b", "main", str(repo))
        git(repo, "config", "user.name", "Dan")
        git(repo, "config", "user.email", "dan@example.invalid")
    return repo
