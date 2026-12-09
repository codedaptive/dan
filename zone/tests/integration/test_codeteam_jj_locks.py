"""codeteam_jj's default ZIT lock, taken for real.

This test takes a real fcntl.flock on a real lock file, which makes it an integration test (rule 11), not a unit
test.
"""

import fcntl
import os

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


def assert_free(path):
    with path.open("a") as other:
        fcntl.flock(other.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        fcntl.flock(other.fileno(), fcntl.LOCK_UN)


def test_zit_lock_default_exclusive_and_released(tmp_path):
    (tmp_path / ".git").mkdir()
    path = tmp_path / ".git" / "codeteam-zit-team%2Fzone-a.lock"
    with jj.zit_lock(tmp_path, "team/zone-a"):
        assert_held(path)
    assert_free(path)
