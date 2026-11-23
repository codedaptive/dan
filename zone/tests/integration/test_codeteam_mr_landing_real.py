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
    monkeypatch.setenv("XDG_CACHE_HOME", str(tmp_path / "cache"))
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
    (request / "a/file").write_text("request work\n")
    call(request, "save", "work")
    return repo, request, config, command, call


@pytest.mark.parametrize("scenario", ["joined", "moved", "conflicted"])
def test_join(mortar, scenario):
    repo, request, config, git, mr = mortar
    saved = git(request, "git", "rev-parse", "HEAD")
    if scenario != "joined":
        other = repo.parent / "other-request"
        mr(repo, "folder", "request", "a", "r2", str(other), "--paths", "a", "--actor", "test")
        if scenario == "moved":
            (other / "a/other").write_text("other work\n")
        else:
            (other / "a/file").write_text("other work\n")
        mr(other, "save", "other work")
        mr(other, "join")
    expected = {
        "joined": layer.JoinResult("joined", {}),
        "moved": layer.JoinResult("moved", {}),
        "conflicted": layer.JoinResult("conflicted", {saved: ("a/file",)}),
    }
    assert layer.join(repo, request, "@-", "zone/a", config=config) == expected[scenario]
    if scenario == "joined":
        assert git(repo, "git", "rev-parse", "zone/a") == saved


def test_squash(mortar):
    repo, request, config, git, mr = mortar
    mr(request, "join")
    result = layer.squash(repo, request, "main", "zone/a", "review a", config=config)
    assert result.conflicted is False
    assert result.commit_id == git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    assert result.change_id in git(repo, "git", "show", "-s", "--format=%B", result.commit_id)
    assert git(repo, "git", "show", f"{result.commit_id}:a/file") == "request work"


@pytest.mark.parametrize("scenario", ["commit", "change-id", "conflicted"])
def test_land(mortar, scenario):
    repo, request, config, git, mr = mortar
    if scenario == "conflicted":
        other = repo.parent / "other-zone-request"
        mr(repo, "folder", "request", "b", "r2", str(other), "--paths", "a", "--actor", "test")
        (other / "a/file").write_text("other work\n")
        mr(other, "save", "other work")
        mr(other, "join")
    mr(request, "join")
    squash = mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    if scenario == "conflicted":
        other_squash = mr(repo, "squash", "b", "--message", "review b", "--actor", "test")
        mr(repo, "land", squash["commit"], "--actor", "test")
        mr(repo, "publish", "--no-push", "--actor", "codeteam-land")
        squash = other_squash
    result = layer.land(repo, repo, "integration", squash["change_id"] if scenario == "change-id" else squash["commit"],
                        "land a", config=config)
    if scenario == "conflicted":
        assert result == layer.Landing(False, None, ("a/file",), ())
    else:
        assert result.landed is True
        assert result.position == git(repo, "git", "rev-parse", "integration")
        assert result.conflicts == ()
        assert git(repo, "git", "show", "integration:a/file") == "request work"


def test_publish(mortar):
    repo, request, config, git, mr = mortar
    mr(request, "join")
    squash = mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    mr(repo, "land", squash["commit"], "--actor", "test")
    base = git(repo, "git", "rev-parse", "main")
    target = git(repo, "git", "rev-parse", "integration")
    assert layer.publish(repo, "main", "integration", base, config=config) == target
    assert git(repo, "git", "rev-parse", "main") == target
    assert git(repo, "git", "--git-dir", str(repo.parent / "remote.git"), "rev-parse", "main") == target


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
