# restart_loops: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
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


def restart_loops(teams: list[Team], tip: str, processes: dict[Path, list[int]], program: Path) -> None:
    """Stop each team's loops in processes and start the team's loop again with program's ensure-loop."""
    for target in teams:
        pids = processes.get(target.manifest, [])
        if not pids:
            continue
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except ProcessLookupError:
                pass
        if not wait_loop_exit(target):
            msg = f"Could not restart codeteam2 loop for {target.manifest.stem} at {tip[:10]}: run.lock still held after 30 s."
            print(msg, file=sys.stderr)
            target.notify(target.c("orchestrator", "orc"), "NOTE", msg)
            continue
        try:
            subprocess.run([str(program), "ensure-loop", str(target.manifest)], check=True)
        except (subprocess.CalledProcessError, OSError) as ex:
            msg = f"Could not restart codeteam2 loop for {target.manifest.stem} at {tip[:10]}: ensure-loop failed: {ex}"
            print(msg, file=sys.stderr)
            target.notify(target.c("orchestrator", "orc"), "NOTE", msg)
            continue
        target.notify(target.c("orchestrator", "orc"), "NOTE",
                      f"Restarted codeteam2 loop for {target.manifest.stem} at {tip[:10]}; no session ended.")
