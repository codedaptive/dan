from __future__ import annotations

from pathlib import Path

from dan.buildq.queue import Queue
from dan.buildq.runner.ccjin_run import job_jin
from dan.buildq.slot.creator_fault import REASON
from dan.buildq.slot.creator_fields import creator_fields
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.buildq.slot.slot_name import SLOT
from dan.buildq.slot.subcommand import subcommand
from dan.model.errors import LockStall
from dan.model.exit_fields import exit_fields


def _needs_creator(ports, code: int, tool: str | None, args: list[str] | None) -> bool:
    return (code == 4 and tool is not None and Path(tool).name == "ccjin"
            and subcommand("ccjin", args or []) == "prove" and job_jin(ports, {"env": ports.env}))


def record_exit(ports, job_file: Path, code: int, *, tool: str | None = None, args: list[str] | None = None) -> None:
    """Settles the job done with the tool's exit, under Q/.lock and only while it still says running
    (SPEC-build-job-exit §2.3). When `tool` and `args` are a ccjin prove that exited 4 on a Jin 2 team, it settles the
    job broken with the creator reason instead, and leaves the creator fault line to the held prove. The wait for
    Q/.lock is bounded by CODETEAM_BUILDQ_LOCK_WAIT seconds. Any failure (Q/.lock that cannot be taken in that time, a
    write that fails) is reported as one stderr line and swallowed: the caller must still end the way the tool did. A
    LockStall also writes the lock-wait fault line, carrying the creator reason on that path, and leaves the job as
    it is for the runner."""
    creator = _needs_creator(ports, code, tool, args)
    outcome = {"state": "broken", **creator_fields(code)} if creator else {"state": "done", **exit_fields(code, "")}
    change = {"finished": ports.clock.now(), "position": None, "hold": None, **outcome}
    try:
        Queue(ports, job_file.parent).update(job_file.stem, change, expect="running")
    except Exception as e:
        ports.report(f"{SLOT}: could not record the build's exit in {job_file}: {type(e).__name__}: {e}")
        if isinstance(e, LockStall):
            lock_wait_fault(ports, e, REASON if creator else None)
