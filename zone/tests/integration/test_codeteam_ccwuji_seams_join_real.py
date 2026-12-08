"""Join, fix-fold and selective save on real ccwuji folders."""
import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("partner", ["b"])
def test_join(seam_repo, partner):
    repo, config, git, ccwuji = seam_repo
    other, request = repo.parent / "other", repo.parent / "request"
    ccwuji(repo, "folder", "request", "b", "b1", str(other), "--paths", "b", "--actor", "test")
    (other / "b/partner").write_text("partner\n")
    ccwuji(other, "save", "partner")
    ccwuji(other, "join")
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--with", partner, "--actor", "test")
    (request / "a/file").write_text("own work\n")
    ccwuji(request, "save", "own work")
    assert layer.join(repo, request, "r1", "zone/a", config=config, with_=(partner,)) == layer.JoinResult("joined", {})
    assert git(repo, "git", "show", "zone/a:a/file") == "own work"


@pytest.mark.parametrize("message", [None])
def test_fold_fix(seam_repo, message):
    repo, config, git, ccwuji = seam_repo
    request, fix = repo.parent / "request", repo.parent / "fix"
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    (request / "a/file").write_text("initial work\n")
    ccwuji(request, "save", "initial")
    ccwuji(request, "join")
    original = layer.squash(repo, request, "main", "zone/a", "review", config=config)
    ccwuji(repo, "folder", "request", "a", "fix1", str(fix), "--paths", "a", "--actor", "test")
    (fix / "a/file").write_text("fixed work\n")
    ccwuji(fix, "save", "fix")
    ccwuji(fix, "join")
    result, _ = layer.fold_fix(repo, "zone/a", "fix1", message=message, config=config)
    assert result.change_id == original.change_id
    assert result.commit_id != original.commit_id
    assert git(repo, "git", "show", f"{result.commit_id}:a/file") == "fixed work"
    assert (repo / ".git/codeteam-squash-zone%2Fa").read_text() == original.change_id + "\n"
    assert (repo / ".git/codeteam-commit-zone%2Fa").read_text() == f"{original.change_id} {result.commit_id}\n"


@pytest.mark.parametrize("path", ["validation/file"])
def test_save_paths(seam_repo, path):
    repo, config, git, ccwuji = seam_repo
    request = repo.parent / "request"
    ccwuji(repo, "folder", "request", "a", "r1", str(request), "--paths", "a", "--actor", "test")
    ccwuji(repo, "folder", "widen", str(request), "validation", "--actor", "test")
    (request / path).write_text("validation work\n")
    saved = layer.save_paths(request, (path,), "save validation", config=config)
    assert len(saved) == 1
    assert saved[0][0] == path
    assert saved[0][1] == "modified"
    assert git(request, "git", "show", f"HEAD:{path}") == "validation work"
    assert layer.save_paths(request, (path,), "save validation", config=config) == ()
