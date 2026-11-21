"""Whether a runner holds Q/.runner.lock, as it does while it serves Q."""
import fcntl
import os


def runner_held(q):
    """Whether a runner holds Q/.runner.lock, as it does while it serves Q: a free lock means none is serving it."""
    try:
        fd = os.open(q / ".runner.lock", os.O_RDWR)
    except FileNotFoundError:
        return False
    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        return True
    finally:
        os.close(fd)
    return False
