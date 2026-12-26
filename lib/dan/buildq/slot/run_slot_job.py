from __future__ import annotations

from pathlib import Path

from dan.buildq.dependencies import SlotPorts
from dan.buildq.queue import Queue
from dan.buildq.runner.ccjin_run import job_jin
from dan.buildq.slot.admission import ensure_runner, wait_in_queue
from dan.buildq.slot.creator_fault import REASON
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.held_prove import held_prove
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.buildq.slot.run_slot import run_slot
from dan.buildq.slot.slot_name import SLOT
from dan.buildq.slot.subcommand import subcommand
from dan.buildq.slot.wait_for_index import wait_for_index
from dan.buildq.slot.worktree import build_worktree
from dan.model.errors import LockStall, QueueUnavailable
from dan.model.exit_fields import exit_fields


def _end_retry(ports: SlotPorts, queue: Queue, job_file: Path, reason: Exception, *, requeued: bool) -> int:
    ports.report(f"{SLOT}: the ccjin retry of {job_file} ended: {type(reason).__name__}: {reason}")
    done = {"state": "done", "finished": ports.clock.now(), "position": None, "hold": None,
            "ting_wait": False, **exit_fields(4, "")}
    try:
        if not requeued or queue.update(job_file.stem, done, expect="queued") is None:
            queue.update(job_file.stem, done, expect="running")
    except (LockStall, OSError) as e:
        ports.report(f"{SLOT}: could not record the build's exit in {job_file}: {type(e).__name__}: {e}")
        if isinstance(e, LockStall):
            lock_wait_fault(ports, e)
    return 4


class _RetryEnded(Exception):
    def __init__(self, code: int) -> None:
        self.code = code


def run_slot_job(ports: SlotPorts, signals: ForwardSignals, job_file: Path, tool: str, args: list[str]) -> int:
    repeated = False

    def mark_repeated() -> None:
        nonlocal repeated
        repeated = True

    def run_once(log: Path | None) -> int:
        return held_prove(ports, signals, tool, args, log=log, on_repeat=mark_repeated, repeated=repeated,
                          owner=job_file)

    def run(ports: SlotPorts, signals: ForwardSignals, tool: str, args: list[str], log: Path | None = None) -> int:
        code = run_once(log)
        if code != 4 or Path(tool).name != "ccjin":
            return code
        if job_jin(ports, {"env": ports.env}):
            if subcommand("ccjin", args) != "prove":
                ports.report(f"{SLOT}: {REASON}")
            return code
        if "--json" in args:
            return code
        q, ticket = job_file.parent, job_file.stem
        queue = Queue(ports, q)
        retry = {"state": "queued", "front": True, "ting_wait": True, "started": None, "position": None, "hold": None}
        job = queue.read(ticket)
        first = job.get("first_started", job.get("started")) if isinstance(job, dict) else None
        if first is not None:
            retry["first_started"] = first
        try:
            if queue.update(ticket, retry, expect="running") is None:
                return code
        except (LockStall, OSError) as e:
            raise _RetryEnded(_end_retry(ports, queue, job_file, e, requeued=False)) from e
        signals.between()
        try:
            wait_for_index(ports, build_worktree(ports) or str(ports.cwd))
            queue.update(ticket, {"ting_wait": False}, expect="queued")
            wait_in_queue(ports, q, job_file, ensure_runner(ports, q))
        except (QueueUnavailable, LockStall, OSError) as e:
            raise _RetryEnded(_end_retry(ports, queue, job_file, e, requeued=True)) from e
        return run_once(log)

    try:
        return run_slot(ports, signals, job_file, run, tool, args)
    except _RetryEnded as ended:
        return ended.code
