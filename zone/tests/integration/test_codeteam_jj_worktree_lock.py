"""A worktree uses its main repository's real ZIT lock."""

import fcntl
import os
import subprocess

import pytest

import codeteam_jj as jj


pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)


def assert_held(path):
    with path.open("a") as other:
        with pytest.raises(BlockingIOError):
            fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)


def test_worktree_uses_main_repository_zit_lock(tmp_path):
    main, wt = tmp_path / "main", tmp_path / "wt"
    env = {**os.environ, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_NOSYSTEM": "1"}
    subprocess.run(["/opt/homebrew/bin/git", "init", str(main)], check=True, env=env)
    subprocess.run(["/opt/homebrew/bin/git", "-C", str(main), "-c", "user.name=t", "-c",
                    "user.email=t@example.com", "commit", "--allow-empty", "-m", "seed"], check=True, env=env)
    subprocess.run(["/opt/homebrew/bin/git", "-C", str(main), "worktree", "add", str(wt)], check=True, env=env)
    lock = main / ".git" / "codeteam-zit-team%2Fzone-a.lock"
    assert jj._zone_file(wt, jj.ZIT_LOCK_PREFIX, "team/zone-a", ".lock").resolve() == lock.resolve()
    with jj.zit_lock(wt, "team/zone-a"):
        assert_held(lock)
