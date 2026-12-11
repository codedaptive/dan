from __future__ import annotations

host: object  # bin/codeteam-land's namespace, set by land_v55.bind before this file runs


@host.contextmanager
def try_exclusive(path: Path) -> Iterator[None]:
    """flock the path without waiting: BlockingIOError while another holder has it. Closing the file releases it."""
    with open(path, "a") as handle:
        host.fcntl.flock(handle.fileno(), host.fcntl.LOCK_EX | host.fcntl.LOCK_NB)
        yield
