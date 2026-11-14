import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
FLOWS = [{"land": {"v55": True}}, {}]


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


@pytest.fixture
def git_calls(codeteam, monkeypatch):
    state = SimpleNamespace(calls=[], warnings=[], remote_returncode=0, push_returncode=0)

    def fake(repo, *args, check=True):
        state.calls.append((repo, *args, check))
        if args == ("remote", "get-url", "origin"):
            return SimpleNamespace(returncode=state.remote_returncode, stderr="")
        return SimpleNamespace(returncode=state.push_returncode, stderr="boom")

    monkeypatch.setattr(codeteam, "git", fake)
    monkeypatch.setattr(codeteam, "warn", state.warnings.append)
    return state


def team(manifest, backup=True):
    return SimpleNamespace(repo="test-repo", base="main", backup=backup, m=manifest)


def test_v1_backup_v55_pushes_to_backup_refs_in_order(codeteam, git_calls):
    codeteam.backup(team({"land": {"v55": True}}), "lane/cli", "integration")

    assert git_calls.calls == [
        ("test-repo", "remote", "get-url", "origin", False),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/lane/cli:refs/backup/lane/cli", False),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/integration:refs/backup/integration", False),
    ]


@pytest.mark.parametrize("manifest", [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}],
                         ids=["absent", "missing", "false", "string"])
def test_v1_backup_v54_pushes_to_heads_in_order(codeteam, git_calls, manifest):
    codeteam.backup(team(manifest), "lane/cli", "integration")

    assert git_calls.calls == [
        ("test-repo", "remote", "get-url", "origin", False),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/lane/cli:refs/heads/lane/cli", False),
        ("test-repo", "push", "-q", "--force", "origin", "refs/heads/integration:refs/heads/integration", False),
    ]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_never_pushes_base(codeteam, git_calls, manifest):
    codeteam.backup(team(manifest), "main")

    assert git_calls.calls == [("test-repo", "remote", "get-url", "origin", False)]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_disabled_makes_no_git_calls(codeteam, git_calls, manifest):
    codeteam.backup(team(manifest, backup=False), "lane/cli")

    assert git_calls.calls == []


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_missing_origin_does_not_push(codeteam, git_calls, manifest):
    git_calls.remote_returncode = 1
    codeteam.backup(team(manifest), "lane/cli")

    assert git_calls.calls == [("test-repo", "remote", "get-url", "origin", False)]


@pytest.mark.parametrize("manifest", FLOWS, ids=["v55", "v54"])
def test_v1_backup_failed_push_warns(codeteam, git_calls, manifest):
    git_calls.push_returncode = 1
    codeteam.backup(team(manifest), "lane/cli")

    assert git_calls.warnings == ["backup push of lane/cli failed: boom"]
