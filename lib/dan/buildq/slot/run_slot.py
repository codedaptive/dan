import json
from pathlib import Path
from typing import Callable

from dan.buildq.queue import Queue
from dan.buildq.slot.admission import wait_in_queue
from dan.buildq.slot.record_exit import record_exit
from dan.model.errors import QueueUnavailable

TOOL_FAULT = 75


def _requeue_fault(ports, job_file: Path, why: QueueUnavailable) -> int:
    reason = f"tool fault requeue-wait: {why}"
    ports.report(f"codeteam-slot: {reason}")
    change = {
        "state": "broken", "finished": ports.clock.now(), "position": None, "hold": None,
        "reason": reason, "fault": "requeue-wait", "exit": TOOL_FAULT, "exit_reason": None,
    }
    try:
        Queue(ports, job_file.parent).update(job_file.stem, change, expect="queued", bounded=False)
    except Exception as e:
        ports.report(f"codeteam-slot: could not record the fault in {job_file}: {type(e).__name__}: {e}")
    return TOOL_FAULT


def _requeued(ports, job_file: Path) -> int | None:
    try:
        job = json.loads(ports.files.read_text(job_file))
    except (OSError, ValueError):
        return None
    if not isinstance(job, dict):
        return None
    return job.get("requeued") or 0


def run_slot(ports, signals, job_file: Path, run: Callable[..., int], tool: str, args: list) -> int:
    """Runs the tool with its output stamping the job's log; when the runner requeued the job (reaped it: its
    requeued count rose since this run started, whatever its state now reads), waits for the turn again and runs it
    again; otherwise records the exit. Returns the last run's code."""
    log = job_file.with_suffix(".log")
    seen = _requeued(ports, job_file) or 0
    while True:
        code = run(ports, signals, tool, args, log=log)
        now = _requeued(ports, job_file)
        if now is None or now <= seen:
            break
        seen = now
        try:
            wait_in_queue(ports, job_file.parent, job_file, ports.clock.now())
        except QueueUnavailable as e:
            return _requeue_fault(ports, job_file, e)
    record_exit(ports, job_file, code)
    return code
