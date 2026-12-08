# cmd_validate_run: runs in bin/codeteam-land's namespace, loaded by land_v55/core.
def cmd_validate_run(team: Team, a) -> dict | None:
    """Run due validations, one runner per team (validate-run.lock); return the last run's row.

    Each run holds validate_lock, so the clone stays on its commit until the run ends; the poll sleep does not hold
    it, so another command may move the clone between runs."""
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
                with validate_lock(team):
                    row, job = run_validation_tick(team, *due)
            if runner_restart(team, "validate-run", job):
                return row
            if a.once:
                return row
            time.sleep(float(team.c("validate_poll_s", 60)))
