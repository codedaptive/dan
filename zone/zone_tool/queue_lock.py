"""Q/.lock for one read-modify-write of a job file, never across a wait, a build or a scan of Q."""
import contextlib
import fcntl
import os


@contextlib.contextmanager
def queue_lock(q):
    """Q/.lock for one read-modify-write of a job file, never across a wait, a build or a scan of Q."""
    fd = os.open(q / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)
