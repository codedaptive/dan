"""Move a zone with a waiting squash and later joined work."""

import pytest

import codeteam_jj as layer


@pytest.mark.parametrize("scenario", ["carried", "joined-again"])
def test_move_zones_carried_only(ccwuji_sandbox, scenario):
    root, git, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"),
                     content="base\n", remote="remote.git")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "test")
    folder = root / "zone-a"
    ccwuji(repo, "folder", "zone", "a", str(folder), "--actor", "test")
    r1 = root / "r1"
    ccwuji(repo, "folder", "request", "a", "r1", str(r1), "--paths", "a", "--actor", "test")
    (r1 / "a/r1-file").write_text("r1 work\n")
    ccwuji(r1, "save", "first work")
    ccwuji(r1, "join")
    old = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")["commit"]
    ref = "refs/wuji/squash/a"
    assert git(repo, "git", "rev-parse", ref) == old
    if scenario == "carried":
        later = root / "r2"
        ccwuji(repo, "folder", "request", "a", "r2", str(later), "--paths", "a", "--actor", "test")
    else:
        later = r1
    (later / "a/later-file").write_text("later work\n")
    ccwuji(later, "save", "later work")
    ccwuji(later, "join")
    b = root / "b-request"
    ccwuji(repo, "folder", "request", "b", "b1", str(b), "--paths", "b", "--actor", "test")
    (b / "b/file").write_text("b work\n")
    ccwuji(b, "save", "b work")
    ccwuji(b, "join")
    b_squash = ccwuji(repo, "squash", "b", "--actor", "test")["commit"]
    ccwuji(repo, "land", b_squash, "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    origin = git(repo, "git", "rev-parse", "main")
    assert git(repo, "git", "rev-parse", f"{old}^") != origin
    assert git(repo, "git", "rev-parse", ref) == old

    result = layer.move_zones(repo, "main", {"zone/a": folder}, published="zone/b",
                              approved={"zone/a": old})["zone/a"]
    assert result.status == "moved"
    after = git(repo, "git", "rev-parse", ref)
    assert result.squash_commit == after
    if scenario == "joined-again":
        assert result.squash == "pending"
        assert after == old
        assert "request r1 has" in result.error
    else:
        assert result.squash == "unchanged"
        source = git(repo, "git", "log", "-1", "--format=%(trailers:key=Wuji-Squash-Of,valueonly)", after)
        carried = git(repo, "git", "log", "--format=%(trailers:key=Wuji-Request,valueonly)", f"{after}^1..{source}")
        assert set(carried.split()) == {"r1"}
        assert git(repo, "git", "rev-parse", f"{after}^") == origin
        files = git(repo, "git", "ls-tree", "-r", "--name-only", after).splitlines()
        assert "a/r1-file" in files
        assert "a/later-file" not in files
        message = git(repo, "git", "log", "-1", "--format=%B", after)
        assert [line for line in message.splitlines() if line.startswith("- ")] == ["- r1: first work"]
