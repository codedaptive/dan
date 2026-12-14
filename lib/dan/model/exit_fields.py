from __future__ import annotations

import signal

RUNNER_STOPPED = "the runner stopped before it started this job"
NO_FRESH_RECORD = "process gone without a fresh record"
ADOPTED = "the runner adopted the job after a restart and could not collect its exit"
CCJIN_NO_VERDICT = ("ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check code among "
                    "them, a kill by signal, or a job the runner adopted after a restart)")


def exit_fields(rc: int | None, unknown_why: str) -> dict:
    """The `exit` and `exit_reason` a settled job records for a process's return code: an exit code as itself with no
    reason; a kill by signal N (rc -N, as subprocess reports it) as -N with `killed by <SIGNAME>`, or `killed by
    signal N` for a number with no name; no return code at all as exit "unknown", with `unknown_why` as the reason."""
    if rc is None:
        return {"exit": "unknown", "exit_reason": unknown_why}
    if rc >= 0:
        return {"exit": rc, "exit_reason": None}
    try:
        name = signal.Signals(-rc).name
    except ValueError:
        name = f"signal {-rc}"
    return {"exit": rc, "exit_reason": f"killed by {name}"}
