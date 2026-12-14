"""The patrol's LANDING REFUSED check: the queue runner's last log line, when it is one of the landing tool's refusals
and the runner is still writing the log.

The queue runner is a launchd job whose log is land/queue-run.log (bin/codeteam-land service_jobs;
share/codeteam_runner_down.py LOGS). A refusal that `die`s ends the runner, and launchd restarts it into the same
refusal, so the queue stops while the team only looks idle (team codegraph: 130 refusals in 9 h, reported only as
TEAM IDLE; REQUEST #6432). The runner prints nothing while the queue is idle (queue_idle_poll), so once a refusal
clears its line stays last; only a log written within fresh_min says the refusal is still happening.
"""
from pathlib import Path

# A stuck runner writes its refusal again at each restart (launchd restarts it after each die) and each poll (an
# entry kept queued is retried), typically minutes apart (team codegraph's: about every 4 min), so a live refusal's log
# is written well within the window. 60 min outlasts the default patrol_min of 30, so a one-off refusal is seen by at
# least one patrol, and a cleared one drops out, so when it recurs it is a new line and wakes the orchestrator again.
REFUSAL_FRESH_MIN = 60

_REFUSALS = (
    # bin/codeteam-land, land_entry's die in queue-run (the other "is checked out in" refusals belong to
    # promote and migrate, which do not write this log)
    "is checked out in",
    # bin/codeteam-land, land_entry
    "a queue entry without current Stage 2/3 records",
    # bin/codeteam-land, move_landing
    "the entry stays queued",
    # bin/land_v55/v54_orc_refusal.py:18, printed by land_entry
    "not by the git landing",
)


def queue_refusals(files, land_dir: str | Path, now: float, fresh_min: float = REFUSAL_FRESH_MIN) -> list[str]:
    """["LANDING REFUSED: <line>"] when land_dir/queue-run.log was written less than fresh_min ago and its last
    non-blank line is a refusal; else []."""
    log = Path(land_dir, "queue-run.log")
    try:
        if now - files.info(log).mtime >= fresh_min * 60:
            return []
        text = files.read_text(log, errors="replace")
    except OSError:
        return []
    line = next((x.strip() for x in reversed(text.splitlines()) if x.strip()), "")
    if any(marker in line for marker in _REFUSALS):
        return [f"LANDING REFUSED: {line}"]
    return []
