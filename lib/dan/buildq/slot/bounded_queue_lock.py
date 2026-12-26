import contextlib
from collections.abc import Iterator
from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.lock_wait_seconds import lock_wait_seconds
from dan.model.errors import LockStall


@contextlib.contextmanager
def bounded_queue_lock(ports: SlotPorts, q: Path, ticket: str) -> Iterator[None]:
    """Q/.lock, held for one read-modify-write of job `ticket`. The wait is bounded by CODETEAM_BUILDQ_LOCK_WAIT
    seconds: when it gives up, LockStall is raised and the body never runs. When Q/.lock cannot be taken at all,
    LockStall is raised with that error as its cause."""
    bound = lock_wait_seconds(ports.env)
    try:
        token = ports.files.lock(q / ".lock", timeout=bound)
    except OSError as error:
        raise LockStall(ticket, bound, cause=error) from error
    if token is None:
        raise LockStall(ticket, bound)
    try:
        yield
    finally:
        ports.files.unlock(token)
