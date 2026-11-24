"""The guard file's lock, for one read-modify-write of it, never across a check or a build."""
import contextlib
import fcntl
import os

from zone_tool._guards_load import GUARD_FILE
from zone_tool.git_dir import git_dir


@contextlib.contextmanager
def guards_lock(folder):
    """<git_dir(folder)>/codeteam-test-guards.json.lock, held for one read-modify-write of the guard file only."""
    fd = os.open(git_dir(folder) / f"{GUARD_FILE}.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)
