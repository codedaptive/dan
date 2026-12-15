"""wo-cut's warm start: a new work order tree is cloned from land/itest's build output when that tree is free.

The lock is tried, never waited for: wo-cut runs inside Claude Code's WorktreeCreate hook, which gives up on a slow
one, and the Stage 5 recheck and queue-run hold the itest lock for a whole integration run. A tree that is not warmed
builds through the caches.
"""

from collections.abc import Callable
from pathlib import Path

from dan.integration.itest_lock import itest_lock

PREPARED = "codeteam-prepared"


def warm_itest(team_root: str | Path, dest: str | Path, clone: Callable[[Path, Path], None], *,
               files, git_dir, copy) -> bool:
    """clone(land/itest, dest) under the itest lock, with its prepared mark; False, copying nothing, when there is
    no land/itest or another holds the lock."""
    folder = Path(team_root) / "land"
    source = folder / "itest"
    if not files.is_dir(source):
        return False
    with itest_lock(folder, files=files, wait=False) as held:
        if not held:
            return False
        clone(source, dest)
        mark = Path(git_dir(str(source))) / PREPARED
        if files.exists(mark):
            copy(mark, Path(git_dir(str(dest))) / PREPARED)
    return True
