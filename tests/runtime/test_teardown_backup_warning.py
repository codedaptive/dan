import importlib.machinery
import importlib.util
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest


ROOT = Path(__file__).resolve().parents[2]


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
def teardown(codeteam, monkeypatch, tmp_path):
    state = SimpleNamespace(calls=[], warnings=[], lines=[], returncode=0, stdout="")

    def fake_git(repo, *args, check=True):
        state.calls.append((repo, *args, check))
        if args[:1] == ("ls-remote",):
            return SimpleNamespace(returncode=state.returncode, stdout=state.stdout, stderr="")
        assert args in (
            ("branch", "-D", "lane/cli"),
            ("config", "--unset", "branch.lane/cli.pushRemote"),
        )
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    monkeypatch.setattr(codeteam, "load_team", lambda t: {
        "created_worktrees": [],
        "created_branches": [{"name": "lane/cli", "repo": "test-repo"}],
    })
    monkeypatch.setattr(codeteam, "load_json", lambda *args: {})
    monkeypatch.setattr(codeteam, "unregister_codegraph", lambda *args, **kwargs: None)
    monkeypatch.setattr(codeteam, "say_line", state.lines.append)
    monkeypatch.setattr(codeteam, "warn", state.warnings.append)
    monkeypatch.setattr(codeteam, "git", fake_git)
    state.team = SimpleNamespace(
        product="test", m={}, sessions_file=tmp_path / "sessions.json",
        team_file=tmp_path / "absent.toml", root=tmp_path, home=tmp_path / "home",
    )
    return state


def test_teardown_backup_warning_v55_backup_exists(codeteam, teardown):
    teardown.team.m = {"land": {"v55": True}}
    teardown.stdout = "abc123\trefs/backup/lane/cli\n"

    codeteam.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert teardown.warnings == [
        "origin has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push origin --delete refs/backup/lane/cli"
    ]
    assert ("test-repo", "ls-remote", "origin", "refs/heads/lane/cli", "refs/backup/lane/cli", False) in teardown.calls


def test_teardown_backup_warning_v55_remote_error(codeteam, teardown):
    teardown.team.m = {"land": {"v55": True}}
    teardown.returncode = 2

    codeteam.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert teardown.warnings == []
    assert ("test-repo", "ls-remote", "origin", "refs/heads/lane/cli", "refs/backup/lane/cli", False) in teardown.calls


def test_teardown_backup_warning_v54_backup_exists(codeteam, teardown):
    codeteam.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert teardown.warnings == [
        "origin has a backup of lane/cli; delete it on GitHub when you no longer want it"
    ]
    assert ("test-repo", "ls-remote", "--exit-code", "--heads", "origin", "lane/cli", False) in teardown.calls


def test_teardown_backup_warning_v54_remote_error(codeteam, teardown):
    teardown.returncode = 2

    codeteam.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert teardown.warnings == []
    assert ("test-repo", "ls-remote", "--exit-code", "--heads", "origin", "lane/cli", False) in teardown.calls
