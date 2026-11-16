import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
BASE = "12345678" + "a" * 32
HEAD = "abcdef01" + "b" * 32
REPO = Path("/scratch/example-repo")


@pytest.fixture(scope="module")
def codeteam():
    environment = os.environ.copy()
    dont_write_bytecode = sys.dont_write_bytecode
    try:
        sys.dont_write_bytecode = True
        if "herdr" in os.environ.get("SSH_AUTH_SOCK", ""):
            os.environ.pop("SSH_AUTH_SOCK")
        for name in ("CT_COMPACT_HOURS", "CT_EXIT_HOURS", "CT_SWAP_IDLE_MIN", "CT_API_RESUME_PER_RUN"):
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


@pytest.fixture
def git_state(codeteam, monkeypatch):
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

    monkeypatch.setattr(codeteam, "git", fake)
    return state


def test_head_at_base_is_accepted(codeteam, git_state):
    git_state.head = BASE
    git_state.ancestor = True
    assert codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main")) == ""


def test_head_ancestor_of_base_is_accepted(codeteam, git_state):
    git_state.ancestor = True
    assert codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main")) == ""


def test_missing_base_bookmark_is_explained(codeteam, git_state):
    git_state.base = ""
    message = codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main"))
    assert str(REPO) in message
    assert "main" in message
    assert "bookmark" in message.lower()


def test_missing_head_is_explained(codeteam, git_state):
    git_state.head = ""
    message = codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main"))
    assert str(REPO) in message
    assert "no commit" in message.lower()
    assert "checked out" in message.lower()


def test_head_not_ancestor_is_explained(codeteam, git_state):
    message = codeteam.jj_base_problem(SimpleNamespace(repo=REPO, base="main"))
    assert str(REPO) in message
    assert "main" in message
    assert "abcdef01" in message
    assert "12345678" in message
