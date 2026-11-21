"""read_warm: a worktree's running warm, from its warm lock."""
from pathlib import Path

from .git_dir import git_dir
from .read_holder import read_holder

# The warm's own timeout (share/claude-hooks/worktree-create.py times it out at 840 s): a warm lock whose holder
# record is unreadable and older than this cannot still be held.
WARM_TIMEOUT_S = 840


def read_warm(worktree, alive_pids, now):
    """The worktree's warm in progress, or None: no lock, a dead holder, or an unreadable lock older than the
    warm's own timeout."""
    gd = git_dir(worktree)
    if not gd:
        return None
    lock = Path(gd) / "codeteam-warm.lock"
    try:
        age = now - lock.stat().st_mtime
    except OSError:
        return None
    holder = read_holder(lock, alive_pids)
    if holder["state"] == "held":
        return {**holder, "elapsed_s": now - (holder["since"] or now)}
    if holder["state"] == "?" and age <= WARM_TIMEOUT_S:
        return {"state": "?", "worktree": str(worktree)}
    return None
