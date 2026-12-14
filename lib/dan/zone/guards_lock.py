"""The guard file's lock, for one read-modify-write of it, never across a check or a build."""
import contextlib
from pathlib import Path

from dan.zone.guard_file import GUARD_FILE
from dan.zone.storage import locked


@contextlib.contextmanager
def guards_lock(folder, *, ports):
    """The guard lock in the worktree Git directory, held for one read-modify-write of the guard file only."""
    with locked(Path(ports.git.git_dir(str(folder))) / f"{GUARD_FILE}.lock", follow=False, ports=ports):
        yield
