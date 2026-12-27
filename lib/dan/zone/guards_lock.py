"""The guard file's lock, for one read-modify-write of it, never across a check or a build."""
import contextlib
from pathlib import Path

from dan.failures.bounded_lock import bounded_lock
from dan.paths.fault_log import fault_log_path
from dan.zone.guard_file import GUARD_FILE
from dan.zone.wait_bound import wait_bound


@contextlib.contextmanager
def guards_lock(folder, *, ports):
    """The guard lock in the worktree Git directory, held for one read-modify-write of the guard file only."""
    path = Path(ports.git.git_dir(str(folder))) / f"{GUARD_FILE}.lock"
    with bounded_lock(ports.files, ports.clock, path, log=fault_log_path(ports.files.expanduser("~")),
                      bound=wait_bound(ports.env, files=ports.files), follow=False):
        yield
