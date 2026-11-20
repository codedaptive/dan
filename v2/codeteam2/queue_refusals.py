"""The patrol's LANDING REFUSED check: the queue runner's last log line, when it is one of the landing tool's refusals.

The queue runner is a launchd job whose log is land/queue-run.log (bin/codeteam-land service_jobs;
share/codeteam_runner_down.py LOGS). A refusal that `die`s ends the runner, and launchd restarts it into the same
refusal, so the queue stops while the team only looks idle (team codegraph: 130 refusals in 9 h, reported only as
TEAM IDLE; REQUEST #6432). The last non-blank line is what the runner said most recently: a refusal there is current.
"""
from pathlib import Path

_REFUSALS = (
    # bin/codeteam-land:3999, land_entry's die in queue-run; also :6018, :6049, :6456 and :6700
    "is checked out in",
    # bin/codeteam-land:3988, land_entry
    "Stage 3 review is not land",
    # bin/codeteam-land:3984, land_entry
    "a queue entry without current Stage 2/3 records",
    # bin/codeteam-land:2418, move_landing
    "the entry stays queued",
    # bin/land_v55/v54_orc_refusal.py:18, printed by land_entry
    "not by the git landing",
)


def queue_refusals(land_dir: str | Path) -> list[str]:
    """["LANDING REFUSED: <line>"] when the last non-blank line of land_dir/queue-run.log is a refusal; else []."""
    try:
        text = Path(land_dir, "queue-run.log").read_text(errors="replace")
    except OSError:
        return []
    line = next((x.strip() for x in reversed(text.splitlines()) if x.strip()), "")
    if any(marker in line for marker in _REFUSALS):
        return [f"LANDING REFUSED: {line}"]
    return []
