# cmd_recheck_run: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_recheck_run(team: Team, a) -> None:
    line_buffered_stdout()
    with (team.dir / "recheck-run.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("a recheck runner is already running")
            return
        while True:
            if runner_restart(team, "recheck-run"):
                return
            job = None
            rows = recheck_ready(team)
            if rows is not None:
                if runner_restart(team, "recheck-run"):
                    return
                job = run_recheck_tick(team, rows)
            if runner_restart(team, "recheck-run", job):
                return
            if a.once:
                return
            if job is None:
                time.sleep(int(team.c("poll_s", 15)))
