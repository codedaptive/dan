from __future__ import annotations

import os
from pathlib import Path
from typing import TYPE_CHECKING

import codeteam_settled_env

from buildq.runner.atomic_write import atomic_write
from buildq.runner.lock_stall import LockStall
from buildq.runner.lock_wait_seconds import lock_wait_seconds
from buildq.runner.read_json import read_json
from buildq.runner.wait_lock import wait_lock
from buildq.runner.well_formed import well_formed

if TYPE_CHECKING:
    from collections.abc import Callable


class Queue:
    """The job files in Q. Readers skip dot-files (locks, temporary files); writers hold Q/.lock."""

    def __init__(self, q: Path):
        self.q = q

    def read(self, ticket: str):
        return read_json(self.q / f"{ticket}.json")

    def all(self) -> list[dict]:
        """Every well-formed job; a file that is not JSON, or lacks a key the runner indexes, is skipped."""
        names = sorted(n for n in os.listdir(self.q) if n.endswith(".json") and not n.startswith("."))
        jobs = ((n[:-len(".json")], self.read(n[:-len(".json")])) for n in names)
        return [job for name, job in jobs if well_formed(job, name)]

    def update(self, ticket: str, change: dict, expect: str | None = None, *,
               waiting: Callable[[], None] | None = None, bounded: bool = True) -> dict | None:
        """Read the job fresh, apply change, write it, all under Q/.lock; None when the job is gone or no longer in
        state `expect`. A job the change leaves settled is written and returned with env `{}` (D560). While another
        process holds Q/.lock, `waiting` (the runner's heartbeat) is called every CODETEAM_BUILDQ_TICK seconds. When
        `bounded` (the runner's writes), the wait is bounded by CODETEAM_BUILDQ_LOCK_WAIT seconds: when it gives up,
        nothing is written and LockStall is raised. With bounded=False (the slot client's exit record, which only it
        can know) the wait has no bound and lasts until Q/.lock is free. When Q/.lock cannot be taken at all (opening
        it or a flock on it fails, the waiting helper's included), nothing is written and LockStall is raised with
        that error as its cause."""
        bound = lock_wait_seconds()
        try:
            fd = wait_lock(self.q / ".lock", waiting, bound if bounded else None)
        except OSError as error:
            raise LockStall(ticket, bound, cause=error) from error
        if fd is None:
            raise LockStall(ticket, bound)
        try:
            job = self.read(ticket)
            if job is None or (expect and job.get("state") != expect):
                return None
            job.update(change)
            job = codeteam_settled_env.settled_env(job)
            atomic_write(self.q / f"{ticket}.json", job, 0o600)
            return job
        finally:
            os.close(fd)
