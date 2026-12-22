"""Answer a job the queue shows running whose process is gone, as buildq's runner settles a job whose exit it could
not collect."""
import json
import math
from pathlib import Path

from dan.model.exit_fields import ADOPTED, NO_FRESH_RECORD, RUNNER_STOPPED, exit_fields
from dan.zone.jin_team import jin_team
from dan.zone.print_done import print_done
from dan.zone.runner_held import runner_held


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


def _reason(job, stopped):
    """Choose the shared break reason in the same order as the runner."""
    if job.get("pid") is None:      # reconcile_run settles a null pid before it looks at anything else
        return RUNNER_STOPPED
    if stopped:
        return job.get("reason")
    return NO_FRESH_RECORD


def answer_gone_job(q, job, *, ports, hung=False):
    """Read a gone job without changing it. Only the runner settles a Jin 2 proof.
    Other jobs with no pid, a hang stop, no fresh record are broken.
    A fresh record supplies the result and, when present, the process exit."""
    stopped = job.get("stopped") is not None
    ccjin = jin_team(job.get("env") or {}, ports=ports)
    if job.get("jin2") or ccjin:
        if hung:
            print("BROKEN: the runner is not responding and the job's process is gone (exit unknown)")
            return 3, job
        if not runner_held(q, ports=ports):
            print("BROKEN: no runner holds the queue and the job process is gone (exit unknown)")
            return 3, job
        print("WAITING: the job's process is gone; buildq's runner settles it")
        print(f"WAITING: zone-tool job wait {job['ticket']}")
        return 4, job
    record = None if job.get("pid") is None or stopped else _fresh_record(job, ports=ports)
    if record is None:
        print(f"BROKEN: {_reason(job, stopped)} (exit unknown, {ADOPTED})")
        return 3, job
    done = {**job, "state": "done", "result": record.get("result"), "finished": ports.clock.now(),
            **exit_fields(record.get("exit"), ADOPTED)}
    print_done(q, done, ports=ports)
    return 0, done
