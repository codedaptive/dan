# cmd_queue_run: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def cmd_queue_run(team, a):
    line_buffered_stdout()
    last_house = last_clean = 0
    while True:
        drive_buildq_restart(team)
        if runner_restart(team, "queue-run"):
            return
        pause = queue_idle_poll(team)
        if pause is not None:
            if a.once:
                return
            time.sleep(pause)
            continue
        last_house, last_clean = queue_maintenance(team, a.once, last_house, last_clean)
        if runner_restart(team, "queue-run"):
            return
        team._restart_job = None
        advanced = advance_queue(team)
        if runner_restart(team, "queue-run", team._restart_job):
            return
        if a.once:
            return
        if advanced:
            continue
        time.sleep(int(team.c("poll_s", 15)))
