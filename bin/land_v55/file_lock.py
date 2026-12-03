from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


@host.contextmanager
def file_lock(path: Path) -> Iterator[None]:
    """An exclusive flock (LOCK_EX) on the file at path, opened "a" so it is created if missing and never truncated,
    held for the block only. The moves record's lock and the approvals lock take this host name, so a test can
    replace both at once."""
    with open(path, "a") as lock:
        host.fcntl.flock(lock.fileno(), host.fcntl.LOCK_EX)
        yield
