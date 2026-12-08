# validate_lock: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
@contextmanager
def validate_lock(team: Team) -> Iterator[None]:
    """Hold team.dir/validate.lock, blocking until it is free, for as long as the block runs.

    The runner holds this lock around each run, so the validation clone stays on its commit until the run ends;
    every other command that moves the clone waits for it. Taken only by a command, or a step it runs with no other
    lock held, never in check_at or anything the runner calls under its hold, or the runner deadlocks on itself."""
    with (team.dir / "validate.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield
