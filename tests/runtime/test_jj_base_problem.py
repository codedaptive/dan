from pathlib import Path
from types import SimpleNamespace

import pytest


BASE = "12345678" + "a" * 32
HEAD = "abcdef01" + "b" * 32
REPO = Path("/scratch/example-repo")


@pytest.fixture
def git_state(runtime_codeteam, monkeypatch):
    state = SimpleNamespace(base=BASE, head=HEAD, ancestor=False)

    def fake(repo, *args, check=True):
        assert repo == REPO
        assert check is False
        if args[0] == "rev-parse":
            refs = [arg.removesuffix("^{commit}") for arg in args[1:]]
            if "refs/heads/main" in refs:
                value = state.base
            elif "HEAD" in refs:
                value = state.head
            else:
                raise AssertionError(f"unexpected rev-parse arguments: {args}")
            return SimpleNamespace(returncode=0 if value else 1, stdout=f"{value}\n" if value else "", stderr="")
        if args[:2] == ("merge-base", "--is-ancestor"):
            assert args[2:] == (state.head, state.base)
            return SimpleNamespace(returncode=0 if state.ancestor else 1, stdout="", stderr="")
        raise AssertionError(f"unexpected git arguments: {args}")

    monkeypatch.setattr(runtime_codeteam, "git", fake)
    return state


def test_head_at_base_is_accepted(runtime_codeteam, git_state):
    git_state.head = BASE
    git_state.ancestor = True
    assert runtime_codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main", m={}, root=Path("/fixture/team"), manifest=Path("/fixture/team.toml"))) == ""


def test_head_ancestor_of_base_is_accepted(runtime_codeteam, git_state):
    git_state.ancestor = True
    assert runtime_codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main", m={}, root=Path("/fixture/team"), manifest=Path("/fixture/team.toml"))) == ""


def test_missing_base_bookmark_is_explained(runtime_codeteam, git_state):
    git_state.base = ""
    message = runtime_codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main", m={}, root=Path("/fixture/team"), manifest=Path("/fixture/team.toml")))
    assert str(REPO) in message
    assert "main" in message
    assert "bookmark" in message.lower()


def test_missing_head_is_explained(runtime_codeteam, git_state):
    git_state.head = ""
    message = runtime_codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main", m={}, root=Path("/fixture/team"), manifest=Path("/fixture/team.toml")))
    assert str(REPO) in message
    assert "no commit" in message.lower()
    assert "checked out" in message.lower()


@pytest.mark.parametrize("manifest,expected,absent", [
    pytest.param({}, "jj new main", "git switch main", id="jj"),
    pytest.param({"land": {"history": "ccwuji"}}, "git switch main", "jj new", id="ccwuji"),
])
def test_head_not_ancestor_is_explained(runtime_codeteam, git_state, manifest, expected, absent):
    message = runtime_codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main", m=manifest, root=Path("/fixture/team"), manifest=Path("/fixture/team.toml")))
    assert str(REPO) in message
    assert "main" in message
    assert "abcdef01" in message
    assert "12345678" in message
    assert expected in message
    assert absent not in message
    if not manifest:
        assert message == ("/scratch/example-repo: HEAD abcdef01 is not on the base main (12345678); "
                           "start the working copy on main (jj new main)")
