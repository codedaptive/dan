"""Revision operations against an isolated real Mortar repository."""

import json
import os
from pathlib import Path
import subprocess

import pytest

import codeteam_jj as layer


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.fixture
def mortar(tmp_path, monkeypatch):
    for name in ("CONFIG", "STATE", "CACHE"):
        monkeypatch.setenv(f"XDG_{name}_HOME", str(tmp_path / name.lower()))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setattr(layer, "JJ", str(tmp_path / "no-jj"))
    manifest = tmp_path / "team.toml"
    manifest.write_text('[land]\nhistory = "mr"\n')
    monkeypatch.setenv("CODETEAM_MANIFEST", str(manifest))
    config = tmp_path / "jj.toml"
    config.write_text('[user]\nname = "test"\n')
    repo, request = tmp_path / "repo", tmp_path / "request"

    def command(cwd, *args):
        return subprocess.run(args, cwd=cwd, check=True, text=True, capture_output=True).stdout.strip()

    command(tmp_path, "git", "init", "--bare", str(tmp_path / "remote.git"))
    command(tmp_path, "git", "init", "-b", "main", str(repo))
    command(repo, "git", "config", "user.name", "Test")
    command(repo, "git", "config", "user.email", "test@example.invalid")
    (repo / "a").mkdir()
    (repo / "a/file").write_text("base\n")
    for args in (("add", "."), ("commit", "-m", "base"),
                 ("remote", "add", "origin", str(tmp_path / "remote.git")),
                 ("push", "origin", "main"), ("branch", "integration"), ("branch", "zone/a")):
        command(repo, "git", *args)
    mr_path = str(Path.home() / ".local/bin/mr")

    def mr(cwd, *args):
        return json.loads(command(cwd, mr_path, *args, "--json"))

    mr(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
       "--zone", "a=a", "--actor", "test")
    mr(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    (request / "a/file").write_text("request work\n")
    mr(request, "save", "work")
    mr(request, "join")
    mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    return repo, request, config, command, mr


@pytest.mark.parametrize("revision_kind",
                         ["change", "change-prefix", "commit", "commit-prefix", "request-head", "bare-at"])
def test_resolve_revision(mortar, revision_kind):
    repo, request, config, git, _ = mortar
    if revision_kind == "bare-at":
        # jj's @ is the working copy, which git never commits: under mr it names no commit, so it is refused.
        with pytest.raises(layer.JjError):
            layer.resolve_revision(request, "@", config=config)
        return
    commit = git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", commit)
    revisions = {"change": change, "change-prefix": change[:8], "commit": commit,
                 "commit-prefix": commit[:8], "request-head": "@-"}
    if revision_kind == "request-head":
        commit = git(request, "git", "rev-parse", "HEAD")
        # mr save writes a Mortar-Change-Id trailer on the request's commit too.
        change = git(request, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", commit)
    assert layer.resolve_revision(request if revision_kind == "request-head" else repo,
                                  revisions[revision_kind], config=config) == (change, commit)


@pytest.mark.parametrize("revision_kind", ["change", "change-prefix", "commit", "commit-prefix"])
def test_current_commit(mortar, revision_kind):
    repo, _, config, git, _ = mortar
    commit = git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", commit)
    revisions = {"change": change, "change-prefix": change[:8], "commit": commit, "commit-prefix": commit[:8]}
    assert layer.current_commit(repo, revisions[revision_kind], config=config) == (change, commit)


@pytest.mark.parametrize("rework,expected", [(False, True), (True, False)], ids=["same-patch", "new-work"])
def test_unchanged_since(mortar, rework, expected):
    repo, _, config, git, mr = mortar
    approved = git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", approved)
    if rework:
        request = repo.parent / "more-work"
        mr(repo, "folder", "request", "a", "r2", str(request), "--paths", "a", "--actor", "test")
        (request / "a/extra").write_text("more work\n")
        mr(request, "save", "more work")
        mr(request, "join")
    mr(repo, "squash", "a", "--message", "review updated", "--actor", "test")
    assert layer.unchanged_since(repo, change, approved, config=config) is expected


@pytest.mark.parametrize("with_approval", [False, True], ids=["show", "rereview"])
def test_show(mortar, with_approval):
    repo, _, config, git, mr = mortar
    approved = git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", approved)
    if with_approval:
        request = repo.parent / "more-work"
        mr(repo, "folder", "request", "a", "r2", str(request), "--paths", "a", "--actor", "test")
        (request / "a/extra").write_text("more work\n")
        mr(request, "save", "more work")
        mr(request, "join")
        mr(repo, "squash", "a", "--message", "review updated", "--actor", "test")
        answer = mr(repo, "rereview", approved, git(repo, "git", "rev-parse", "refs/mortar/squash/a"),
                    "--actor", "test")
        assert layer.show(repo, change, config=config, approved=approved) == "\n".join(answer["lines"])
    else:
        text = layer.show(repo, change, config=config, approved=None)
        assert "a/file" in text
        assert "+request work" in text


@pytest.mark.parametrize("fix_kind", ["change", "commit"], ids=["change-id", "commit-id"])
def test_fix_diff(mortar, fix_kind):
    repo, _, config, git, _ = mortar
    commit = git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", commit)
    reviewed = git(repo, "git", "rev-parse", f"{commit}^")
    text = layer.fix_diff(repo, reviewed, change if fix_kind == "change" else commit, config=config)
    assert "a/file" in text
    assert "+request work" in text


@pytest.mark.parametrize("paths", [["a"]], ids=["squashed-change"])
def test_fix_folder(mortar, paths):
    repo, _, config, git, mr = mortar
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)",
                 "refs/mortar/squash/a")
    parent = repo.parent / "fixes"
    parent.mkdir()
    result_change, commit, folder, name = layer.fix_folder(repo, parent, change, paths, config=config)
    assert result_change == change
    assert name == "fix-" + change[:12]
    assert folder == parent / name
    assert folder.is_dir()
    assert commit == git(folder, "git", "rev-parse", "HEAD") == git(repo, "git", "rev-parse", "zone/a")
    assert git(folder, "git", "branch", "--show-current") == f"req/a/{name}"
    assert f"worktree {folder}" in git(repo, "git", "worktree", "list", "--porcelain").splitlines()
    # mr folder remove refuses a folder with no snapshot ref; in codeteam's flow Kong saved before.
    mr(folder, "save", "fix")
    layer.remove_folder(repo, name, config=config)
    assert not folder.exists()
