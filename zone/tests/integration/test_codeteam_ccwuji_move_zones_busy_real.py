"""Move zones while ccwuji's land lock is held and released."""

import os
import subprocess
import time

import codeteam_jj as layer


def test_move_zones_busy_real(tmp_path, monkeypatch, ccwuji_sandbox):
    config, git, ccwuji, make_repo = ccwuji_sandbox
    repo = make_repo("Test", ("a", "b"), ("integration", "zone/a", "zone/b"), content="base\n", remote="remote.git")
    git(repo, "git", "checkout", "zone/a")
    (repo / "a/file").write_text("request work\n")
    git(repo, "git", "add", "a/file")
    git(repo, "git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid", "commit", "-m", "work")
    git(repo, "git", "checkout", "main")
    ccwuji(repo, "init", "--origin", "main", "--integration", "integration", "--remote", "origin",
           "--zone", "a=a", "--zone", "b=b", "--require-none", "--actor", "test")
    folders = {"zone/a": repo.parent / "zone-a"}
    ccwuji(repo, "folder", "zone", "a", str(folders["zone/a"]), "--actor", "test")
    squash = ccwuji(repo, "squash", "a", "--message=review a", "--actor", "test")
    ccwuji(repo, "land", squash["commit"], "--actor", "test")
    ccwuji(repo, "publish", "--no-push", "--actor", "test")
    lock = repo / ".git/wuji/locks/land.lock"
    holder = tmp_path / "holder"
    hostname = subprocess.check_output(["hostname"], text=True).strip()
    holder.write_text(f"pid={os.getpid()}\nhost={hostname}\nkey=test\nsince={int(time.time())}\n")
    os.link(holder, lock)
    before = git(repo, "git", "rev-parse", "main")
    def no_sleep(_seconds):
        raise AssertionError("move_zones must not wait")
    monkeypatch.setattr(time, "sleep", no_sleep)
    try:
        result = layer.move_zones(repo, "main", folders, config=config, published="zone/a")
        assert result["zone/a"].status == "later"
        assert git(repo, "git", "rev-parse", "main") == before
    finally:
        lock.unlink(missing_ok=True)
    result = layer.move_zones(repo, "main", folders, config=config, published="zone/a")
    assert result["zone/a"].status == "moved"
