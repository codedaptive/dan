"""In a real ccwuji request folder opened with a partner zone, the clean check counts the request's own unsaved edit
and none of the partner's files."""

import os
import subprocess

import pytest

from codeteam_jj_seen_changes import jj_seen_changes


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def test_jj_seen_changes_ccwuji_with_partner(ccwuji_sandbox):
    _, command, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("test", ("a", "b"), ("integration", "zone/a", "zone/b"))
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "codeteam-land")
    partner = repo.parent / "partner"
    ccwuji(repo, "folder", "request", "b", "b1", str(partner), "--paths", "b", "--actor", "codeteam-land")
    (partner / "b/file").write_text("partner change\n")
    ccwuji(partner, "save", "partner change")
    ccwuji(partner, "join")
    assert command(repo, "git", "show", "zone/b:b/file") == "partner change"
    assert command(repo, "git", "show", "zone/a:b/file") == "b"

    root = repo.parent / "request"
    ccwuji(repo, "folder", "request", "a", "r1", str(root), "--paths", "a", "--with", "b",
           "--actor", "codeteam-land")

    def git(*args, cwd):
        return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout

    # The request's own unsaved edit still counts: only the partner's files must not.
    (root / "a" / "own").write_text("own edit\n")
    status = git("status", "--porcelain", cwd=root)
    assert not any(line[3:].startswith("b/") for line in status.splitlines()), status
    sparse = tuple(git("sparse-checkout", "list", cwd=root).splitlines())
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", cwd=root).split("\0")
    assert jj_seen_changes(root, sparse, untracked, git) == ([], ["a/own"]), status
