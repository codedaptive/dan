# restart_lock: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
@contextmanager
def restart_lock(qdir: Path) -> Iterator[Path]:
    rdir = qdir.parent / "restart"
    rdir.mkdir(parents=True, exist_ok=True)
    with (rdir / ".lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield rdir
