# cmd_validate_run: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_validate_run(team: Team, a) -> dict | None:
    line_buffered_stdout()
    with (team.dir / "validate-run.lock").open("w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            print("a validation runner is already running")
            return None
        while True:
            drive_buildq_restart(team)
            if runner_restart(team, "validate-run"):
                return None
            row = None
            job = None
            due = due_validation(team)
            if due is not None:
                if runner_restart(team, "validate-run"):
                    return None
                row, job = run_validation_tick(team, *due)
            if runner_restart(team, "validate-run", job):
                return row
            if a.once:
                return row
            time.sleep(float(team.c("validate_poll_s", 60)))
