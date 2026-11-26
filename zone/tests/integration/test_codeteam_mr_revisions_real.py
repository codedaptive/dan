"""Revision operations against an isolated real Mortar repository."""

import os

import pytest

import codeteam_jj as layer


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def _mortar(root, patch, sandbox):
    config, command, mr, make_repo = sandbox
    patch.setattr(layer, "JJ", str(root / "no-jj"))
    repo = make_repo("Test", ("a",), ("integration", "zone/a"), content="base\n", remote="remote.git")
    request = root / "request"
    mr(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
       "--zone", "a=a", "--actor", "test")
    mr(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    (request / "a/file").write_text("request work\n")
    mr(request, "save", "work")
    mr(request, "join")
    mr(repo, "squash", "a", "--message", "review a", "--actor", "test")
    return repo, request, config, command, mr


@pytest.fixture
def mortar(tmp_path, monkeypatch, mr_sandbox):
    return _mortar(tmp_path, monkeypatch, mr_sandbox)


@pytest.fixture(scope="module")
def shared_mortar(mr_module_sandbox):
    """The rows that only read the repo share this one build; the rows that write to it take `mortar`."""
    root, patch, sandbox = mr_module_sandbox
    return _mortar(root, patch, sandbox)


@pytest.mark.parametrize("revision_kind",
                         ["change", "change-prefix", "commit", "commit-prefix", "request-head", "bare-at"])
def test_resolve_revision(shared_mortar, revision_kind):
    repo, request, config, git, _ = shared_mortar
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
def test_current_commit(shared_mortar, revision_kind):
    repo, _, config, git, _ = shared_mortar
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
def test_show(request, with_approval):
    repo, _, config, git, mr = request.getfixturevalue("mortar" if with_approval else "shared_mortar")
    approved = git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", approved)
    if with_approval:
        more = repo.parent / "more-work"
        mr(repo, "folder", "request", "a", "r2", str(more), "--paths", "a", "--actor", "test")
        (more / "a/extra").write_text("more work\n")
        mr(more, "save", "more work")
        mr(more, "join")
        mr(repo, "squash", "a", "--message", "review updated", "--actor", "test")
        answer = mr(repo, "rereview", approved, git(repo, "git", "rev-parse", "refs/mortar/squash/a"),
                    "--actor", "test")
        assert layer.show(repo, change, config=config, approved=approved) == "\n".join(answer["lines"])
    else:
        text = layer.show(repo, change, config=config, approved=None)
        assert "a/file" in text
        assert "+request work" in text


@pytest.mark.parametrize("fix_kind", ["change", "commit"], ids=["change-id", "commit-id"])
def test_fix_diff(shared_mortar, fix_kind):
    repo, _, config, git, _ = shared_mortar
    commit = git(repo, "git", "rev-parse", "refs/mortar/squash/a")
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)", commit)
    reviewed = git(repo, "git", "rev-parse", f"{commit}^")
    text = layer.fix_diff(repo, reviewed, change if fix_kind == "change" else commit, config=config)
    assert "a/file" in text
    assert "+request work" in text


def test_fix_folder(mortar):
    repo, _, config, git, mr = mortar
    change = git(repo, "git", "log", "-1", "--format=%(trailers:key=Mortar-Change-Id,valueonly)",
                 "refs/mortar/squash/a")
    parent = repo.parent / "fixes"
    parent.mkdir()
    result_change, commit, folder, name = layer.fix_folder(repo, parent, change, ["a"], config=config)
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
