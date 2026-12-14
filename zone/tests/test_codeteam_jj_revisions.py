"""Revision selection and diffs using the in-memory Git object store."""
import pytest
from dan.model.errors import JjError


@pytest.fixture
def revision(history, tmp_path):
    git, repo = history.git, str(tmp_path)
    change = "klmnopqrstuv"
    git.working(repo).files["a/file"] = b"request work\n"
    git.stage(repo)
    commit = git.commit(repo, f"review a\n\nWuji-Change-Id: {change}")
    git.update_ref(repo, "refs/wuji/squash/a", commit)
    return history, repo, change, commit


@pytest.mark.parametrize("kind", ["change", "change-prefix", "commit", "commit-prefix", "request-head", "bare-at"])
def test_resolve_revision(revision, kind):
    flow, repo, change, commit = revision
    if kind == "bare-at":
        with pytest.raises(JjError):
            flow.resolve_revision(repo, "@")
        return
    names = {"change": change, "change-prefix": change[:8], "commit": commit,
             "commit-prefix": commit[:8], "request-head": "@-"}
    assert flow.resolve_revision(repo, names[kind]) == (change, commit)


@pytest.mark.parametrize("kind", ["change", "commit"])
def test_current_commit(revision, kind):
    flow, repo, change, commit = revision
    assert flow.current_commit(repo, change if kind == "change" else commit) == (change, commit)


@pytest.mark.parametrize("kind", ["change", "commit"])
def test_fix_diff(revision, kind):
    flow, repo, change, commit = revision
    reviewed = flow.git.resolve(repo, commit + "^")
    text = flow.fix_diff(repo, reviewed, change if kind == "change" else commit)
    assert "a/file" in text
    assert "+request work" in text


@pytest.mark.parametrize("present", [True, False], ids=["squashed", "absent"])
def test_squash_out(revision, present):
    flow, repo, change, commit = revision
    if not present:
        flow.git.update_ref(repo, "refs/wuji/squash/a", None, expected=commit)
    assert flow.squash_out(repo, None, "main", "zone/a") == (change if present else None)


def test_commit_of(revision):
    flow, repo, change, commit = revision
    assert flow.commit_of(repo, "HEAD") == commit
    assert flow.commit_of(repo, change) == ""
    assert flow.commit_of(repo, "@") == ""
