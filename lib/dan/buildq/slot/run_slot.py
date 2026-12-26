from pathlib import Path
from typing import Callable

from dan.buildq.is_always import is_always
from dan.buildq.queue import Queue
from dan.buildq.read_json import read_json
from dan.buildq.slot.admission import wait_in_queue
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.buildq.slot.record_exit import record_exit
from dan.buildq.slot.settle_unused import settle_unused
from dan.buildq.slot.slot_name import SLOT
from dan.model.errors import LockStall, QueueUnavailable
from dan.model.exit_fields import exit_fields

TOOL_FAULT = 75
QUEUE_FAULT = 7
REAPED = "ARGV started and the runner's reap stopped it"
WALL_TIME = "ARGV started and the runner stopped it at its wall time"


def _requeue_fault(ports, job_file: Path, why: QueueUnavailable) -> int:
    reason = f"tool fault requeue-wait: {why}"
    lines = [reason]
    change = {
        "state": "broken", "finished": ports.clock.now(), "position": None, "hold": None,
        "reason": reason, "fault": "requeue-wait", **exit_fields(None, reason),
    }
    try:
        Queue(ports, job_file.parent).update(job_file.stem, change, expect="queued")
    except Exception as e:
        lines.append(f"could not record the fault in {job_file}: {type(e).__name__}: {e}")
        if isinstance(e, LockStall):
            lock_wait_fault(ports, e)
    for line in lines:
        ports.report(f"{SLOT}: {line}")
    return TOOL_FAULT


def _reaped_always(ports, job_file: Path) -> int:
    line = (f"{SLOT}: job {job_file.stem}: {REAPED}, so its effects may stand and a retry is not known to be "
            f"safe; it is not run again")
    if not settle_unused(ports, job_file, REAPED):
        line += f"; job {job_file.stem} could not be settled"
    ports.report(line)
    return QUEUE_FAULT


def _wall_time_always(ports, job_file: Path) -> int:
    ports.report(f"{SLOT}: job {job_file.stem}: {WALL_TIME}, so its effects may stand and a retry is not known "
                 f"to be safe; it is not run again")
    return QUEUE_FAULT


def _job(ports, job_file: Path) -> dict | None:
    job = read_json(ports.files, job_file)
    return job if isinstance(job, dict) else None


def _wall_time_stopped(job: dict) -> bool:
    return job.get("state") == "broken" and job.get("fault") == "wall-time"


def run_slot(ports, signals, job_file: Path, run: Callable[..., int], tool: str, args: list) -> int:
    """Runs the tool with its output stamping the job's log. When the runner requeued the job (reaped it: its
    requeued count rose since this run started, whatever its state now reads), an --always job is settled and never
    run again, with one line saying ARGV started and was stopped, and returns 7; any other job waits for the turn
    again and runs again (75 when that wait faults). When the runner stopped an --always job at its wall time (the
    job reads broken with fault wall-time), it writes nothing, never runs it again, says in one line that ARGV started
    and the runner stopped it at its wall time, and returns 7. Otherwise records the exit and returns the last run's
    code."""
    log = job_file.with_suffix(".log")
    seen = (_job(ports, job_file) or {}).get("requeued") or 0
    while True:
        code = run(ports, signals, tool, args, log=log)
        job = _job(ports, job_file)
        if job is None:
            break
        now = job.get("requeued") or 0
        if now <= seen:
            if is_always(job) and _wall_time_stopped(job):
                return _wall_time_always(ports, job_file)
            break
        if is_always(job):
            return _reaped_always(ports, job_file)
        seen = now
        try:
            wait_in_queue(ports, job_file.parent, job_file, ports.clock.now())
        except QueueUnavailable as e:
            return _requeue_fault(ports, job_file, e)
    record_exit(ports, job_file, code, tool=tool, args=args)
    return code
