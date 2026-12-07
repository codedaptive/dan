"""In real colocated jj workspaces the clean check drops a landing-set member's merge partner staged files,
including a clean merge of a file changed by both sides, and keeps the member's own changes, a partner file edited
on disk, an own edit folded into @, a one-parent @'s staged edit and partner files of a two-parent @ outside a set."""

import os
import subprocess

import pytest

from codeteam_jj_seen_changes import jj_seen_changes


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("case,expected,member", [
    pytest.param("clean", None, True, id="clean-two-parent-merge"),
    pytest.param("both-changed", None, True, id="both-sides-changed-clean-merge"),
    pytest.param("own-staged-both-folded", "src/m.txt", True, id="own-staged-edit-on-both-changed-path-folded-into-at"),
    pytest.param("partner-disk", "src/p.txt", True, id="partner-file-edited-on-disk"),
    pytest.param("own-staged", "src/a.txt", True, id="own-staged-edit-in-merge"),
    pytest.param("own-staged-partner", "src/p.txt", True, id="own-staged-edit-on-partner-path"),
    pytest.param("one-parent", "src/a.txt", False, id="one-parent-staged-edit"),
    pytest.param("outside-set", "src/p.txt", False, id="two-parent-outside-set"),
])
def test_jj_seen_changes_merge(seen_changes_workspace, case, expected, member):
    ws, git, jj, seen_changes, mark_member = seen_changes_workspace
    if member:
        mark_member()
    if case != "one-parent":
        base = "main"
        if case in ("both-changed", "own-staged-both-folded"):
            jj("new", "main", "-m", "shared base", cwd=ws)
            (ws / "src/m.txt").write_text("first\nmiddle\nlast\n")
            base = jj("log", "-r", "@", "--no-graph", "-T", "commit_id", cwd=ws)
        jj("new", base, "-m", "partner", cwd=ws)
        (ws / "src/p.txt").write_text("partner\n")
        if case in ("both-changed", "own-staged-both-folded"):
            (ws / "src/m.txt").write_text("first\nmiddle\npartner last\n")
        partner = jj("log", "-r", "@", "--no-graph", "-T", "commit_id", cwd=ws)
        jj("new", base, "-m", "own", cwd=ws)
        if case in ("both-changed", "own-staged-both-folded"):
            (ws / "src/m.txt").write_text("own first\nmiddle\nlast\n")
        own = jj("log", "-r", "@", "--no-graph", "-T", "commit_id", cwd=ws)
        jj("new", own, partner, cwd=ws)
        parents = jj("log", "-r", "@", "--no-graph", "-T",
                     'parents.map(|p| p.commit_id()).join("\\n")', cwd=ws).splitlines()
        assert parents == [own, partner]
        assert git("rev-parse", "HEAD", cwd=ws).strip() == own
        if case in ("both-changed", "own-staged-both-folded"):
            assert "src/m.txt" in git("diff", "--cached", "--name-only", "-z", cwd=ws).split("\0")
    if case == "partner-disk":
        (ws / "src/p.txt").write_text("edited partner\n")
    if case in ("own-staged", "one-parent"):
        (ws / "src/a.txt").write_text("edited own\n")
        git("add", "src/a.txt", cwd=ws)
    if case == "own-staged-partner":
        (ws / "src/p.txt").write_text("edited own\n")
        git("add", "src/p.txt", cwd=ws)
    if case == "own-staged-both-folded":
        (ws / "src/m.txt").write_text("own first\nnew own edit\npartner last\n")
        git("add", "src/m.txt", cwd=ws)
        jj("st", cwd=ws)
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", cwd=ws).split("\0")
    tracked, untracked = seen_changes(ws, ("src",), untracked, git)
    assert untracked == []
    if expected is None:
        assert tracked == []
    elif case == "own-staged-both-folded":
        assert tracked == [expected]
    else:
        assert expected in tracked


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
