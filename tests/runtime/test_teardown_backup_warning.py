from types import SimpleNamespace

import pytest


@pytest.fixture
def teardown(runtime_codeteam, monkeypatch, tmp_path):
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

    monkeypatch.setattr(runtime_codeteam, "load_team", lambda t: {
        "created_worktrees": [],
        "created_branches": [{"name": "lane/cli", "repo": "test-repo"}],
    })
    monkeypatch.setattr(runtime_codeteam, "load_json", lambda *args: {})
    monkeypatch.setattr(runtime_codeteam, "unregister_codegraph", lambda *args, **kwargs: None)
    monkeypatch.setattr(runtime_codeteam, "say_line", state.lines.append)
    monkeypatch.setattr(runtime_codeteam, "warn", state.warnings.append)
    monkeypatch.setattr(runtime_codeteam, "git", fake_git)
    state.team = SimpleNamespace(
        product="test", m={}, sessions_file=tmp_path / "sessions.json",
        team_file=tmp_path / "absent.toml", root=tmp_path, home=tmp_path / "home",
    )
    return state


def test_teardown_backup_warning_v55_backup_exists(runtime_codeteam, teardown):
    teardown.team.m = {"land": {"v55": True}}
    teardown.stdout = "abc123\trefs/backup/lane/cli\n"

    runtime_codeteam.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert teardown.warnings == [
        "origin has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push origin --delete refs/backup/lane/cli"
    ]
    assert ("test-repo", "ls-remote", "origin", "refs/heads/lane/cli", "refs/backup/lane/cli", False) in teardown.calls


def test_teardown_backup_warning_v55_remote_error(runtime_codeteam, teardown):
    teardown.team.m = {"land": {"v55": True}}
    teardown.returncode = 2

    runtime_codeteam.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert teardown.warnings == []
    assert ("test-repo", "ls-remote", "origin", "refs/heads/lane/cli", "refs/backup/lane/cli", False) in teardown.calls


def test_teardown_backup_warning_v54_backup_exists(runtime_codeteam, teardown):
    runtime_codeteam.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert teardown.warnings == [
        "origin has a backup of lane/cli; delete it on GitHub when you no longer want it"
    ]
    assert ("test-repo", "ls-remote", "--exit-code", "--heads", "origin", "lane/cli", False) in teardown.calls


def test_teardown_backup_warning_v54_remote_error(runtime_codeteam, teardown):
    teardown.returncode = 2

    runtime_codeteam.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert teardown.warnings == []
    assert ("test-repo", "ls-remote", "--exit-code", "--heads", "origin", "lane/cli", False) in teardown.calls
