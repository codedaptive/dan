import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]
V55 = {"land": {"v55": True}}
V54 = [{}, {"land": {}}, {"land": {"v55": False}}, {"land": {"v55": "true"}}]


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
    state = SimpleNamespace(calls=[], warnings=[], returncode=0, stdout="")

    def fake(repo, *args, check=True):
        state.calls.append((repo, *args, check))
        return SimpleNamespace(returncode=state.returncode, stdout=state.stdout, stderr="")

    monkeypatch.setattr(codeteam, "git", fake)
    monkeypatch.setattr(codeteam, "warn", state.warnings.append)
    return state


def test_remote_backup_warning_v55_exact_git_call(codeteam, git_calls):
    result = codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert result is None
    assert git_calls.calls == [
        ("test-repo", "ls-remote", "origin", "refs/heads/lane/cli", "refs/backup/lane/cli", False)
    ]


def test_remote_backup_warning_v55_backup_only(codeteam, git_calls):
    git_calls.stdout = "abc123\trefs/backup/lane/cli\n"

    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert git_calls.warnings == [
        "origin has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push origin --delete refs/backup/lane/cli"
    ]


def test_remote_backup_warning_v55_head_only(codeteam, git_calls):
    git_calls.stdout = "abc123\trefs/heads/lane/cli\n"

    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert git_calls.warnings == [
        "origin has a backup of lane/cli at refs/heads/lane/cli; delete it on GitHub when you no longer want it"
    ]


def test_remote_backup_warning_v55_neither_on_error(codeteam, git_calls):
    git_calls.returncode = 2

    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert git_calls.warnings == []


def test_remote_backup_warning_v55_empty_success(codeteam, git_calls):
    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert git_calls.warnings == []


def test_remote_backup_warning_v55_error_with_matching_output(codeteam, git_calls):
    git_calls.returncode = 2
    git_calls.stdout = "abc123\trefs/backup/lane/cli\n"

    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert git_calls.warnings == []


def test_remote_backup_warning_v55_both_in_canonical_order(codeteam, git_calls):
    git_calls.stdout = "abc123\trefs/backup/lane/cli\ndef456\trefs/heads/lane/cli\n"

    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert git_calls.warnings == [
        "origin has a backup of lane/cli at refs/heads/lane/cli, refs/backup/lane/cli; "
        "delete refs/heads/lane/cli on GitHub when you no longer want it, and delete refs/backup/lane/cli "
        "with: git push origin --delete refs/backup/lane/cli"
    ]


def test_remote_backup_warning_v55_tail_matches_ignored(codeteam, git_calls):
    git_calls.stdout = (
        "abc123\trefs/backup/x/refs/heads/lane/cli\n"
        "def456\trefs/backup/x/refs/backup/lane/cli\n"
    )

    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert git_calls.warnings == []


def test_remote_backup_warning_v55_ignores_noise_among_exact_refs(codeteam, git_calls):
    git_calls.stdout = "abc123\trefs/backup/x/refs/heads/lane/cli\ndef456\trefs/backup/lane/cli\n"

    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=V55), "test-repo", "lane/cli")

    assert git_calls.warnings == [
        "origin has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push origin --delete refs/backup/lane/cli"
    ]


@pytest.mark.parametrize("manifest", V54, ids=["absent", "missing", "false", "string"])
def test_remote_backup_warning_v54_exact_git_call_and_warning(codeteam, git_calls, manifest):
    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=manifest), "test-repo", "lane/cli")

    assert git_calls.calls == [
        ("test-repo", "ls-remote", "--exit-code", "--heads", "origin", "lane/cli", False)
    ]
    assert git_calls.warnings == [
        "origin has a backup of lane/cli; delete it on GitHub when you no longer want it"
    ]


@pytest.mark.parametrize("manifest", V54, ids=["absent", "missing", "false", "string"])
def test_remote_backup_warning_v54_nonzero_does_not_warn(codeteam, git_calls, manifest):
    git_calls.returncode = 2

    codeteam.remote_backup_warning(SimpleNamespace(repo="test-repo", m=manifest), "test-repo", "lane/cli")

    assert git_calls.calls == [
        ("test-repo", "ls-remote", "--exit-code", "--heads", "origin", "lane/cli", False)
    ]
    assert git_calls.warnings == []
