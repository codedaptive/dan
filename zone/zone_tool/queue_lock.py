"""Q/.lock for one read-modify-write of a job file, never across a wait or a build."""
import contextlib
import fcntl
import os


@contextlib.contextmanager
def queue_lock(q):
    """Q/.lock for one read-modify-write of a job file, never across a wait or a build."""
    fd = os.open(q / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)
