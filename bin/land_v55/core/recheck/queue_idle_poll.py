# queue_idle_poll: runs in bin/codeteam-land's namespace, loaded by land_v55/core.

def queue_idle_poll(team: Team) -> float | None:
    if halted(team):
        return 30
    if runner_unmoved(team, "queue-run"):
        return int(team.c("poll_s", 15))
    return None
