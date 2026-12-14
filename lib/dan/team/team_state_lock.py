"""Team.state_lock, bound in the class body in team/team.py."""
from collections.abc import Iterator
from contextlib import contextmanager


@contextmanager
def state_lock(self) -> Iterator[None]:
    # Lock a separate, stable inode: replacing state.json must not replace the lock itself.
    files = self.ports.files
    token = files.lock(self.dir / "state.lock", mode=0o666)
    try:
        yield
    finally:
        files.unlock(token)
