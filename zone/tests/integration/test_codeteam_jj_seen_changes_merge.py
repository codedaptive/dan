"""In real colocated jj workspaces the clean check drops a landing-set member's merge partner staged files
and keeps the member's own changes, a partner file edited on disk, a one-parent @'s staged edit and the
partner files of a two-parent @ outside a set."""

import os

import pytest


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


@pytest.mark.parametrize("case,expected,member", [
    pytest.param("clean", None, True, id="clean-two-parent-merge"),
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
        jj("new", "main", "-m", "partner", cwd=ws)
        (ws / "src/p.txt").write_text("partner\n")
        partner = jj("log", "-r", "@", "--no-graph", "-T", "commit_id", cwd=ws)
        jj("new", "main", "-m", "own", cwd=ws)
        own = jj("log", "-r", "@", "--no-graph", "-T", "commit_id", cwd=ws)
        jj("new", own, partner, cwd=ws)
        parents = jj("log", "-r", "@", "--no-graph", "-T",
                     'parents.map(|p| p.commit_id()).join("\\n")', cwd=ws).splitlines()
        assert parents == [own, partner]
        assert git("rev-parse", "HEAD", cwd=ws).strip() == own
    if case == "partner-disk":
        (ws / "src/p.txt").write_text("edited partner\n")
    if case in ("own-staged", "one-parent"):
        (ws / "src/a.txt").write_text("edited own\n")
        git("add", "src/a.txt", cwd=ws)
    if case == "own-staged-partner":
        (ws / "src/p.txt").write_text("edited own\n")
        git("add", "src/p.txt", cwd=ws)
    untracked = git("ls-files", "--others", "--exclude-standard", "-z", cwd=ws).split("\0")
    tracked, untracked = seen_changes(ws, ("src",), untracked, git)
    assert untracked == []
    if expected is None:
        assert tracked == []
    else:
        assert expected in tracked
