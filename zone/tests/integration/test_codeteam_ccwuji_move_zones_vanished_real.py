"""Move zones when a request folder disappears during the walk."""

import shutil
import time

import codeteam_jj as layer


def test_move_zones_vanished_real(tmp_path, monkeypatch, ccwuji_sandbox):
    config, git, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), content="base\n", remote="remote.git")
    git(repo, "git", "checkout", "zone/a")
    (repo / "a/file").write_text("request work\n")
    git(repo, "git", "add", "a/file")
    git(repo, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "work")
    git(repo, "git", "checkout", "main")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "test")
    folders = {"zone/a": repo.parent / "zone-a", "zone/b": repo.parent / "zone-b"}
    for name, folder in folders.items():
        ccwuji(repo, "folder", "zone", name.removeprefix("zone/"), str(folder), "--actor", "test")
    other = repo.parent / "b-request"
    ccwuji(repo, "folder", "request", "b", "r2", str(other), "--paths", "b", "--actor", "test")
    squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    ccwuji(repo, "land", squash["commit"], "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    (other / ".git").unlink()
    def no_sleep(_seconds):
        raise AssertionError("move_zones must not wait")
    monkeypatch.setattr(time, "sleep", no_sleep)
    result = layer.move_zones(repo, "main", folders, config=config, published="zone/a")
    assert [result[key].status for key in folders] == ["failed", "failed"]
    assert all("git could not find the git dir of" in result[key].error and str(other) in result[key].error
               for key in folders)
    shutil.rmtree(other)
    result = layer.move_zones(repo, "main", folders, config=config, published="zone/a")
    assert [result[key].status for key in folders] == ["moved", "moved"]
