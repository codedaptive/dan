"""Answer a job the queue shows running whose process is gone, as buildq's runner settles a job whose exit it could
not collect."""
import json
import math
from pathlib import Path

from dan.model.exit_fields import ADOPTED, CCJIN_NO_VERDICT, NO_FRESH_RECORD, RUNNER_STOPPED, exit_fields
from dan.zone.jin_team import jin_team
from dan.zone.print_done import print_done


def _fresh_record(job, *, ports):
    """The job's record as a dict when its file parses as one and is newer than job["record_mtime"] (any age when
    that is null), else None: the test of buildq's finish_run for a record this run wrote."""
    path = job.get("record")
    if not path:
        return None
    try:
        mtime = ports.files.info(path).mtime
        record = json.loads(ports.files.read_text(Path(path)))
    except (OSError, ValueError):
        return None
    return record if isinstance(record, dict) and mtime > (job.get("record_mtime") or -math.inf) else None


def _reason(job, stopped, ccjin):
    """Choose the shared break reason in the same order as the runner."""
    if job.get("pid") is None:      # reconcile_run settles a null pid before it looks at anything else
        return RUNNER_STOPPED
    if stopped:
        return job.get("reason")
    if ccjin:
        return CCJIN_NO_VERDICT
    return NO_FRESH_RECORD


def answer_gone_job(q, job, *, ports):
    """(exit code, job) for a running job whose process is gone, read the way buildq's finish_run settles a job it
    adopted (no exit code collected), except finish_run's `answered` case, which is not read; the job file is never
    written. A job with a null pid (reconcile_run settles it before finish_run reads anything), a job the hang backstop
    stopped ("stopped" set), a ccjin job (jin_team on the job's env) and a job with no fresh record (_fresh_record) are
    broken: (3, job) after one `BROKEN: <reason> (exit unknown, <ADOPTED>)` line, the shape job wait prints for
    a settled broken job, with _reason's reason. A fresh record makes it
    done: print_done prints a copy with state "done", the record's result, finished now, and the exit from the
    record's "exit" (exit_fields; "unknown" with ADOPTED when it has none), and (0, that copy) is returned."""
    # A job the hang backstop stopped is broken whatever its record says, as finish_run settles it.
    stopped = job.get("stopped") is not None
    ccjin = jin_team(job.get("env") or {}, ports=ports)
    record = None if job.get("pid") is None or stopped or ccjin else _fresh_record(job, ports=ports)
    if record is None:
        print(f"BROKEN: {_reason(job, stopped, ccjin)} (exit unknown, {ADOPTED})")
        return 3, job
    done = {**job, "state": "done", "result": record.get("result"), "finished": ports.clock.now(),
            **exit_fields(record.get("exit"), ADOPTED)}
    print_done(q, done, ports=ports)
    return 0, done
