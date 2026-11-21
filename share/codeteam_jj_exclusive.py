"""_exclusive: the flock that waits, and _try_exclusive, the one that never waits, for codeteam_jj._exclusive."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.contextmanager
def _exclusive(path):
    # Closing the file releases the flock, on error too.
    with open(path, "a") as handle:
        host.fcntl.flock(handle.fileno(), host.fcntl.LOCK_EX)
        yield


@host.contextmanager
def _try_exclusive(path):
    # Yields whether the lock was taken; never waits, so a held ZIT lock postpones a zone's move (§9.3).
    with open(path, "a") as handle:
        try:
            host.fcntl.flock(handle.fileno(), host.fcntl.LOCK_EX | host.fcntl.LOCK_NB)
            taken = True
        except BlockingIOError:
            taken = False
        yield taken
