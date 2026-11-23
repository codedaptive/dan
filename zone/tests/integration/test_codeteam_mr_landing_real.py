"""Landing operations against an isolated Mortar repository."""

import contextlib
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
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", "/dev/null")
    # Any jj start fails the row: under mr no jj runs.
    monkeypatch.setattr(layer, "JJ", str(tmp_path / "no-jj"))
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
    before = git(repo, "git", "rev-parse", "zone/a")
    assert layer.join(repo, request, "@-", "zone/a", config=config) == expected[scenario]
    if scenario == "joined":
        assert git(repo, "git", "rev-parse", "zone/a") == saved
    if scenario == "conflicted":
        assert git(repo, "git", "rev-parse", "zone/a") == before


@pytest.mark.parametrize("message", [pytest.param("review a", id="ordinary"), pytest.param("--json", id="json-flag")])
def test_squash(mortar, message):
    repo, request, config, git, mr = mortar
    mr(request, "join")
    result = layer.squash(repo, request, "main", "zone/a", message, config=config)
    assert result.conflicted is False
    assert result.commit_id == git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    assert git(repo, "git", "log", "-1", "--format=%s", "refs/mortar/squash/a") == message
    assert result.change_id
    assert result.change_id == git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)",
                                   "refs/mortar/squash/a")
    assert git(repo, "git", "show", f"{result.commit_id}:a/file") == "request work"


@pytest.mark.parametrize("scenario", ["commit", "change-id", "change-prefix", "conflicted"])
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
    revisions = {"change-id": squash["change_id"], "change-prefix": squash["change_id"][:8]}
    result = layer.land(repo, repo, "integration", revisions.get(scenario, squash["commit"]), "land a", config=config)
    if scenario == "conflicted":
        assert result == layer.Landing(False, None, ("a/file",), ())
    else:
        assert result.landed is True
        assert result.position == git(repo, "git", "rev-parse", "integration")
        assert result.conflicts == ()
        assert git(repo, "git", "show", "integration:a/file") == "request work"


@pytest.mark.parametrize("scenario", ["published", "resquash-unchanged", "conflicted",
                                      "current-stale", "current-at-origin"])
def test_move_zones(mortar, scenario):
    repo, request, config, git, mr = mortar
    folders = {"zone/a": repo.parent / "zone-a"}
    mr(repo, "folder", "zone", "a", str(folders["zone/a"]), "--actor", "test")
    approved = {}
    if scenario != "published":
        folders["zone/b"] = repo.parent / "zone-b"
        mr(repo, "folder", "zone", "b", str(folders["zone/b"]), "--actor", "test")
        other = repo.parent / "b-request"
        path = "a" if scenario == "conflicted" else "b"
        mr(repo, "folder", "request", "b", "r2", str(other), "--paths", path, "--actor", "test")
        (other / path / "file").write_text("b work\n")
        mr(other, "save", "b work")
        b_commit = git(other, "git", "rev-parse", "HEAD")
        mr(other, "join")
        if scenario in ("resquash-unchanged", "current-stale", "current-at-origin"):
            b_squash = mr(repo, "squash", "b", "--message", "review b", "--actor", "test")
            if scenario == "resquash-unchanged":
                approved["zone/b"] = b_squash["commit"]
    mr(request, "join")
    squash = mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    mr(repo, "land", squash["commit"], "--actor", "test")
    mr(repo, "publish", "--no-push", "--actor", "test")
    if scenario in ("current-stale", "current-at-origin"):
        answer = mr(repo, "after-publish", "a", "--move", "b", "--actor", "test")
        print("after-publish current:", answer["current"])
        assert git(repo, "git", "rev-parse", "refs/mortar/squash/b") == b_squash["commit"]
        if scenario == "current-at-origin":
            b_squash = mr(repo, "squash", "b", "--message", "review b", "--actor", "test")
            approved["zone/b"] = b_squash["commit"]
        answer = mr(repo, "after-publish", "a", "--move", "b", "--actor", "test")
        print("after-publish current before layer:", answer["current"])
        assert "b" in answer["current"]
        assert git(repo, "git", "rev-parse", "refs/mortar/squash/b^") == git(
            repo, "git", "rev-parse", "main" if scenario == "current-at-origin" else "main^")
    result = layer.move_zones(repo, "main", folders, config=config, approved=approved, published="zone/a")
    assert result["zone/a"].status == "moved"
    assert result["zone/a"].squash is None
    if scenario in ("current-stale", "current-at-origin"):
        assert result["zone/b"].status == "moved"
        after = git(repo, "git", "rev-parse", "refs/mortar/squash/b")
        if scenario == "current-stale":
            assert result["zone/b"].squash == "pending"
            assert result["zone/b"].squash_commit == after
            assert after != b_squash["commit"]
            assert git(repo, "git", "rev-parse", f"{after}^") == git(repo, "git", "rev-parse", "main")
            assert git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)",
                       after) == b_squash["change_id"]
            assert git(repo, "git", "show", "-s", "--format=%s", after) == "review b"
        else:
            assert (result["zone/b"].squash, result["zone/b"].squash_commit) == (None, None)
            assert after == b_squash["commit"]
    if scenario == "resquash-unchanged":
        assert result["zone/b"].status == "moved"
        assert result["zone/b"].squash == "unchanged"
        assert result["zone/b"].squash_commit == git(repo, "git", "rev-parse", "refs/mortar/squash/b")
        assert git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)",
                   "refs/mortar/squash/b") == b_squash["change_id"]
        assert git(repo, "git", "show", "-s", "--format=%s", "refs/mortar/squash/b") == "review b"
    if scenario == "conflicted":
        assert result["zone/b"].status == "conflicted"
        assert result["zone/b"].conflicts == {b_commit: ("a/file",)}
        assert result["zone/b"].squash is None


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


@pytest.mark.parametrize("scenario", ["clean", "conflict"])
def test_mr_reader_contract_would_merge(mortar, scenario):
    repo, request, config, git, mr = mortar
    if scenario == "conflict":
        other = repo.parent / "other-zone-request"
        mr(repo, "folder", "request", "b", "r2", str(other), "--paths", "a", "--actor", "test")
        (other / "a/file").write_text("other work\n")
        mr(other, "save", "other work")
        mr(other, "join")
    mr(request, "join")
    mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    if scenario == "conflict":
        mr(repo, "squash", "b", "--message", "review b", "--actor", "test")
        mr(repo, "land", git(repo, "git", "rev-parse", "refs/mortar/squash/b"), "--actor", "test")
        mr(repo, "publish", "--no-push", "--actor", "codeteam-land")
    commit = git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    expected = {"clean": layer.MergeCheck(True, ()), "conflict": layer.MergeCheck(False, ("a/file",))}
    assert layer.would_merge(repo, "integration", commit, "review a", config=config) == expected[scenario]


@pytest.mark.parametrize("scenario", ["squashed", "absent"])
def test_mr_reader_contract_squash_out(mortar, scenario):
    repo, request, config, git, mr = mortar
    expected = None
    if scenario == "squashed":
        mr(request, "join")
        mr(repo, "squash", "a", "--message", "a: first", "--actor", "test")
        expected = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)",
                       "refs/mortar/squash/a")
        assert expected
    assert layer.squash_out(repo, request, "main", "zone/a", config=config) == expected


@pytest.mark.parametrize("scenario", ["more-work", "relabel", "dash-message", "absent"])
def test_mr_reader_contract_rework(mortar, scenario):
    repo, request, config, git, mr = mortar
    if scenario == "absent":
        with pytest.raises(layer.JjError, match="zone zone/a has no squash to rework"):
            layer.rework(repo, request, "main", "zone/a", config=config)
        return
    mr(request, "join")
    mr(repo, "squash", "a", "--message", "a: first", "--actor", "test")
    ref = "refs/mortar/squash/a"
    before = git(repo, "git", "rev-parse", ref)
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", ref)
    assert change
    if scenario == "more-work":
        other = repo.parent / "more-work"
        mr(repo, "folder", "request", "a", "r2", str(other), "--paths", "a", "--actor", "test")
        (other / "a/new-file").write_text("new work\n")
        mr(other, "save", "more work")
        mr(other, "join")
    message = {"relabel": "a: relabel", "dash-message": "-x relabel"}.get(scenario)
    result = layer.rework(repo, request, "main", "zone/a", config=config, message=message,
                          lock=lambda path: contextlib.nullcontext())
    after = git(repo, "git", "rev-parse", ref)
    assert result == layer.Squash(change, after, False)
    assert git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", ref) == change
    assert git(repo, "git", "log", "-1", "--format=%s", ref) == (message or "a: first")
    if scenario == "more-work":
        assert after != before
        assert git(repo, "git", "show", f"{after}:a/new-file") == "new work"
        # mr writes its request lines and trailers after the caller's text; a rework that carried the old squash's
        # into the caller's text would stack a second request paragraph and a second trailer block.
        full = git(repo, "git", "log", "-1", "--format=%B", ref)
        paragraphs = full.split("\n\n")
        assert paragraphs[0] == "a: first"
        assert [p for p in paragraphs if p and all(line.startswith("- ") for line in p.splitlines())] == [
            "- r1: work\n- r2: more work"]
        assert full.count("Mortar-Change-Id:") == 1
