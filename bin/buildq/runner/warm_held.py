import fcntl
import os


def warm_held(path) -> bool:
    """True while another process holds flock on the worktree's warm lock: its warm is still running."""
    if not path:
        return False
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)                                      # closing releases a lock this probe just took
    return False
