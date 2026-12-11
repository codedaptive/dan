# wait_loop_exit: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def wait_loop_exit(target: Team) -> bool:
    lock_path = (target.root if "worktree_root" in target.m else
                 Path.home() / "devlop" / f"{target.m['product']}-team") / "team" / "v2" / "run.lock"
    if not lock_path.exists():
        return True
    # Promotion has already moved the base; a stuck loop must not hold up all other restarts.
    deadline = time.monotonic() + 30
    with lock_path.open("a") as lock:
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                fcntl.flock(lock, fcntl.LOCK_UN)
                return True
            except BlockingIOError:
                remaining = deadline - time.monotonic()
                if remaining <= 0:
                    return False
                time.sleep(min(0.1, remaining))
