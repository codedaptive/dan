# codechi:test zit
from pathlib import Path
from types import SimpleNamespace

from dan.model.process import Result

import pytest


@pytest.fixture
def teardown(runtime_session, monkeypatch, tmp_path):
    state = SimpleNamespace(calls=[], warnings=[], lines=[], returncode=0, stdout="")

    def fake_git(request):
        _, _, repo, *args = request.argv
        args = tuple(args)
        state.calls.append((repo, *args))
        if args[:1] == ("ls-remote",):
            return 0, Result(state.returncode, state.stdout.encode())
        if args == ("remote", "get-url", "origin"):
            return 0, Result(0, b"/public/team.git")
        assert args in (
            ("branch", "-D", "lane/cli"),
            ("config", "--unset", "branch.lane/cli.pushRemote"),
        )
        return 0, Result(0)

    monkeypatch.setattr(runtime_session, "load_team", lambda t: {
        "created_worktrees": [],
        "created_branches": [{"name": "lane/cli", "repo": "test-repo"}],
    })
    monkeypatch.setattr(runtime_session, "load_json", lambda *args: {})
    monkeypatch.setattr(runtime_session, "unregister_codegraph", lambda *args, **kwargs: None)
    monkeypatch.setattr(runtime_session, "say_line", state.lines.append)
    monkeypatch.setattr(runtime_session, "warn", state.warnings.append)
    runtime_session.ports.proc.programs["git"] = fake_git
    runtime_session.ports.proc.programs["hostname"] = lambda request: (0, Result(0, b"omega.local\n"))
    state.team = SimpleNamespace(
        product="test", repo="test-repo", m={}, mirror_remote=None, sessions_file=tmp_path / "sessions.json",
        team_file=tmp_path / "absent.toml", root=tmp_path, home=tmp_path / "home",
    )
    return state


def test_teardown_backup_warning_v55_backup_exists(runtime_session, teardown):
    teardown.team.m = {"land": {"v55": True}}
    teardown.stdout = "abc123\trefs/backup/lane/cli\n"
    target = "/Volumes/ColdStorage/backups/team-backup.git"
    runtime_session.ports.files.ensure_folder(Path(target))
    runtime_session.ports.files.ensure_folder(Path("test-repo"))

    runtime_session.cmd_teardown(teardown.team, SimpleNamespace(dry_run=False))

    assert ("test-repo", "init", "--bare", "-q", target) not in teardown.calls
    assert teardown.warnings == [
        f"{target} has a backup of lane/cli at refs/backup/lane/cli; delete it with: git push {target} --delete refs/backup/lane/cli"
    ]
    assert ("test-repo", "ls-remote", "origin", "refs/heads/lane/cli") in teardown.calls
    assert ("test-repo", "ls-remote", target, "refs/backup/lane/cli") in teardown.calls
