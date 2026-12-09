"""zit_try_lock: take a zone's ZIT lock only if it is free, for codeteam_jj.zit_try_lock."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.contextmanager
def zit_try_lock(repo, zone, *, lock=None):
    """Hold the zone's ZIT lock if it is free; never waits. `lock` takes the lock file's path and must yield a bool,
    True when taken and False when another holder has it (as _try_exclusive does); land's
    bin/land_v55/try_exclusive.py yields None and raises instead, so it is not a fit. Raises JjError naming the zone
    when the lock is held, and what zit_lock raises: ValueError for an empty zone, JjError for a repo with no `.git` or a worktree whose common folder git cannot name."""
    @host.contextmanager
    def taken_or_raise(path):
        with (lock or host._try_exclusive)(path) as taken:
            if not taken:
                raise host.JjError(f"the ZIT lock of zone {zone} is held by another holder")
            yield

    with host.zit_lock(repo, zone, lock=taken_or_raise):
        yield
