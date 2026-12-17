# codechi:test rit
"""The deck reads origin from a clone or linked checkout without calling Git."""
import pytest

from dan.fakes.git import FakeGit
from dan.runtime.team import Team
from types import SimpleNamespace
from dan.testing.deck import fake_deck


@pytest.mark.parametrize("linked", [False, True])
@pytest.mark.parametrize("origin,expected", [
    ("git@github.com:codedaptive/moot-ee-bench.git", "moot-ee-bench"),
    ("https://example.invalid/org/a.git/", "a"),
    (None, "repo-folder"),
])
def test_repo_name(tmp_path, linked, origin, expected):
    ports = fake_deck()
    git = FakeGit(ports.clock)
    repo = str(tmp_path / "repo-folder")
    git.init(repo)
    if origin:
        git.set_config(repo, "remote.origin.url", origin)
    if linked:
        git.stage(repo)
        git.commit(repo, "root", allow_empty=True)
        other = str(tmp_path / "lane")
        git.add_worktree(repo, other, "HEAD", detached=True)
        repo = other
    team = SimpleNamespace(_repo_name="", session=SimpleNamespace(repo_name_of=git.checkout_name), repo=repo)
    assert Team.repo_name.fget(team) == expected
    assert not ports.proc.processes
