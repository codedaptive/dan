"""Answer a job the queue shows running whose process is gone, as buildq's runner settles an adopted job."""
import json
import math
import os
import sys
import time
from pathlib import Path

from zone_tool.jin_team import jin_team
from zone_tool.print_done import print_done

# bin goes last on sys.path, as run_here puts it, so buildq imports without shadowing zone_tool or the stdlib.
sys.path.append(str(Path(__file__).resolve().parent.parent.parent / "bin"))
from buildq.exit_fields import exit_fields  # noqa: E402

_NOT_COLLECTED = "the job's process is gone and zone-tool could not collect its exit"
# buildq's CCJIN_NO_VERDICT (runner_reconcile.py), the reason the runner settles a gone ccjin job with. settle_ccjin's
# shorter NO_VERDICT_REASON is for a fallback job whose exit is known, which this exit list would misname.
_CCJIN_GONE = ("ccjin gave no pass or fail verdict (exit 2: a check-file or lane problem; 5: refused before any "
               "run)")


def _fresh_record(job):
    """The job's record as a dict when its file parses as one and is newer than job["record_mtime"] (any age when
    that is null), else None: the test of buildq's finish_run for a record this run wrote."""
    path = job.get("record")
    if not path:
        return None
    try:
        mtime = os.stat(path).st_mtime
        record = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) and mtime > (job.get("record_mtime") or -math.inf) else None


def _reason(job, stopped, ccjin):
    """The reason buildq's runner settles the same job broken with, so `job wait` and `job status` say the same, checked
    in the runner's order: for a null pid `the runner stopped before it started this job` (runner_reconcile.py,
    reconcile_run, first); a stopped job's own `hung:` reason; for a ccjin job _CCJIN_GONE; else `process gone without
    a fresh record` (finish_run). The texts are copied: buildq keeps them in runner_reconcile.py."""
    if job.get("pid") is None:      # reconcile_run settles a null pid before it looks at anything else
        return "the runner stopped before it started this job"
    if stopped:
        return job.get("reason")
    if ccjin:
        return _CCJIN_GONE
    return "process gone without a fresh record"


def answer_gone_job(q, job):
    """(exit code, job) for a running job whose process is gone, read the way buildq's finish_run settles a job it
    adopted (no exit code collected), except finish_run's `answered` case, which is not read; the job file is never
    written. A job with a null pid (reconcile_run settles it before finish_run reads anything), a job the hang backstop
    stopped ("stopped" set), a ccjin job (jin_team on the job's env) and a job with no fresh record (_fresh_record) are
    broken: (3, job) after one `BROKEN: <reason> (exit unknown, <_NOT_COLLECTED>)`
    line, the shape job wait prints for a settled broken job, with _reason's reason. A fresh record makes it done:
    print_done prints a copy with state "done", the record's result, finished now, and the exit from the record's
    "exit" (exit_fields; "unknown" with _NOT_COLLECTED when it has none), and (0, that copy) is returned."""
    # A job the hang backstop stopped is broken whatever its record says, as finish_run settles it.
    stopped = job.get("stopped") is not None
    ccjin = jin_team(job.get("env") or {})
    record = None if job.get("pid") is None or stopped or ccjin else _fresh_record(job)
    if record is None:
        print(f"BROKEN: {_reason(job, stopped, ccjin)} (exit unknown, {_NOT_COLLECTED})")
        return 3, job
    done = {**job, "state": "done", "result": record.get("result"), "finished": time.time(),
            **exit_fields(record.get("exit"), _NOT_COLLECTED)}
    print_done(q, done)
    return 0, done
