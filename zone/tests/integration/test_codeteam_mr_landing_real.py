"""Landing operations against an isolated Mortar repository."""

import json
from pathlib import Path
import subprocess

import pytest

import codeteam_jj as layer


@pytest.fixture
def mortar(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "mr"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')
    repo = tmp_path / "repo"
    remote = tmp_path / "remote.git"
    request = tmp_path / "request"

    def command(cwd, *args):
        return subprocess.run(args, cwd=cwd, check=True, text=True, capture_output=True).stdout.strip()

    command(tmp_path, "git", "init", "--bare", str(remote))
    command(tmp_path, "git", "init", "-b", "main", str(repo))
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    for zone in ("a", "b"):
        (repo / zone).mkdir()
        (repo / zone / "file").write_text("base\n")
    command(repo, "git", "add", ".")
    command(repo, "git", "commit", "-m", "base")
    command(repo, "git", "remote", "add", "origin", str(remote))
    command(repo, "git", "push", "origin", "main")
    for branch in ("integration", "zone/a", "zone/b"):
        command(repo, "git", "branch", branch)
    mr = str(Path.home() / ".local/bin/mr")

    def call(cwd, *args):
        return json.loads(command(cwd, mr, *args, "--json"))

    call(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
         "--zone", "a=a", "--zone", "b=b", "--actor", "test")
    call(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    (request / "a/file").write_text("base\nrequest work\n")
    call(request, "save", "work")
    return repo, request, config, command, call


def test_join(mortar):
    repo, request, config, git, _ = mortar
    saved = git(request, "git", "rev-parse", "HEAD")
    assert layer.join(repo, request, "@-", "zone/a", config=config) == layer.JoinResult("joined", {})
    assert git(repo, "git", "rev-parse", "zone/a") == saved


def test_squash(mortar):
    repo, request, config, git, mr = mortar
    mr(request, "join")
    result = layer.squash(repo, request, "main", "zone/a", "review a", config=config)
    assert result.conflicted is False
    assert result.commit_id == git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    assert result.change_id in git(repo, "git", "show", "-s", "--format=%B", result.commit_id)
    assert git(repo, "git", "show", f"{result.commit_id}:a/file") == "base\nrequest work"


@pytest.mark.parametrize("by_change_id", [False, True], ids=["commit", "change-id"])
def test_land(mortar, by_change_id):
    repo, request, config, git, mr = mortar
    mr(request, "join")
    squash = mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    result = layer.land(repo, repo, "integration", squash["change_id"] if by_change_id else squash["commit"],
                        "land a", config=config)
    assert result.landed is True
    assert result.position == git(repo, "git", "rev-parse", "integration")
    assert result.conflicts == ()
    assert git(repo, "git", "show", "integration:a/file") == "base\nrequest work"


def test_publish(mortar):
    repo, request, config, git, mr = mortar
    mr(request, "join")
    squash = mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    mr(repo, "land", squash["commit"], "--actor", "test")
    base = git(repo, "git", "rev-parse", "main")
    target = git(repo, "git", "rev-parse", "integration")
    assert layer.publish(repo, "main", "integration", base, config=config) == target
    assert git(repo, "git", "rev-parse", "main") == target
    assert git(repo, "git", "--git-dir", str(repo.parent / "remote.git"), "rev-parse", "main") == base


def test_reset_integration(mortar):
    repo, request, config, git, mr = mortar
    mr(request, "join")
    squash = mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    mr(repo, "land", squash["commit"], "--actor", "test")
    base = git(repo, "git", "rev-parse", "main")
    assert layer.reset_integration(repo, "integration", "main", config=config) == base
    assert git(repo, "git", "rev-parse", "integration") == base


def test_withdraw(mortar):
    repo, request, config, git, mr = mortar
    mr(request, "join")
    squash = mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    kept = []
    result = layer.withdraw(repo, request, "main", "zone/a", config=config, keep=kept.append)
    assert result == layer.Squash(squash["change_id"], squash["commit"], False)
    assert kept == [squash["commit"]]
    assert git(repo, "git", "for-each-ref", "--format=%(refname)", "refs/mortar/squash/a") == ""
