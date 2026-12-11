"""Team.state_lock, bound in the class body in team/team.py."""
from collections.abc import Iterator
from contextlib import contextmanager
import fcntl


@contextmanager
def state_lock(self) -> Iterator[None]:
    # Lock a separate, stable inode: replacing state.json must not replace the lock itself.
    with (self.dir / "state.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
