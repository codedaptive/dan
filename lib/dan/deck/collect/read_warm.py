"""read_warm: a worktree's running warm, from its warm lock."""
from pathlib import Path

from dan.paths.git import git_dir
from dan.paths.new_stored_names import NEW_STORED
from dan.paths.old_stored_names import OLD_STORED
from .read_holder import read_holder


def read_warm(ports, worktree, alive_pids, now):
    """The worktree's warm in progress, "?" or None. None: no lock, a dead holder, or an unreadable holder while the
    live pids are known. "?": a lock exists and the live pids are unknown (ps failed)."""
    gd = git_dir(ports.files, worktree)
    if not gd:
        return None
    for name in (NEW_STORED.warm_lock, OLD_STORED.warm_lock):
        lock = Path(gd) / name
        try:
            ports.files.info(lock)
            break
        except OSError:
            continue
    else:
        return None
    holder = read_holder(ports, lock, alive_pids)
    if holder["state"] == "held":
        return {**holder, "elapsed_s": now - (holder["since"] or now)}
    if holder["state"] == "?" and alive_pids is None:
        return {"state": "?", "worktree": str(worktree)}
    return None
