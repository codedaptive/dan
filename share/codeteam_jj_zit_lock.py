"""zit_lock: hold a zone's ZIT lock, for codeteam_jj.zit_lock."""

host: object  # a live view of share/codeteam_jj.py's namespace, set before this file runs by codeteam_jj_load_with_host on codeteam_jj's behalf


@host.contextmanager
def zit_lock(repo, zone, *, lock=None):
    """Hold the zone's ZIT lock: join, squash, rework and withdraw take it (withdraw here, and bin/land_v55/jj_withdraw.py's jj_withdraw), so they never overlap each other, and wait while the coordinator holds it for the zone's ZITs (SPEC v5.5 §5.1, §6.2); move_zones, and codeteam-land squash-withdraw (which holds it across its checks and the withdraw and tells jj_withdraw not to take it again), only try it and never wait. The lock file sits where _zone_file puts it: the repo's `.git` folder, or for a git worktree (whose `.git` is a file) the main repository's common git folder; a repo with no `.git`, or a worktree whose common folder git cannot name, raises JjError."""
    if not zone:
        raise ValueError("a zone name is required")
    state = host.Path(repo) / host.STATE_FOLDER[host.history()]
    path = host._zone_file(repo, host.ZIT_LOCK_PREFIX, zone, ".lock")
    # The folder the lock goes in, not `.git` itself: a worktree whose git call fails falls back to `<repo>/.git`,
    # which is a file there, so the lock could not be opened.
    if not path.parent.is_dir():
        raise host.JjError(f"no {state.name.lstrip('.')} repository at {repo}")
    with (lock or host._exclusive)(path):
        yield
