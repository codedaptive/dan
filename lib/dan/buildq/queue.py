from __future__ import annotations

import contextlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.lock_wait_seconds import lock_wait_seconds
from dan.buildq.read_json import read_json
from dan.buildq.runner.job_env_keep import job_env_keep
from dan.buildq.runner.job_env_patterns import job_env_patterns
from dan.buildq.tick_seconds import tick_seconds
from dan.buildq.well_formed import well_formed
from dan.model.errors import LockStall

if TYPE_CHECKING:
    from collections.abc import Callable

    from dan.buildq.dependencies import Ports


@contextlib.contextmanager
def queue_lock(ports, q):
    """Q/.lock, held only for one read-modify-write of a job file, never across a wait or a build: the runner
    takes the same lock for its own edits."""
    token = ports.files.lock(q / ".lock")
    try:
        yield
    finally:
        ports.files.unlock(token)


def store_job(ports, q, ticket, job):
    saved = ports.rules.settled_env(job)
    if "env" in saved:
        saved = saved.copy()
        saved["env"], dropped = job_env_keep(saved["env"], *job_env_patterns(ports, q))
        names = set(saved.pop("env_dropped", None) or []).union(dropped)
        if names:
            saved["env_dropped"] = sorted(names)
    ports.files.write_atomic(q / f"{ticket}.json", json.dumps(saved), mode=0o600)
    return saved


class Queue:
    """The job files in Q. Readers skip dot-files (locks, temporary files); writers hold Q/.lock."""

    def __init__(self, ports: Ports, q: Path):
        self.q = q
        self.ports = ports

    def read(self, ticket: str):
        return read_json(self.ports.files, self.q / f"{ticket}.json")

    def all(self) -> list[dict]:
        """Every well-formed job; a file that is not JSON, or lacks a key the runner indexes, is skipped."""
        names = sorted(n for n in self.ports.files.list_folder(self.q) if n.endswith(".json") and not n.startswith("."))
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
        bound = lock_wait_seconds(self.ports.env)
        try:
            fd = self._lock(waiting, bound if bounded else None)
        except OSError as error:
            raise LockStall(ticket, bound, cause=error) from error
        if fd is None:
            raise LockStall(ticket, bound)
        try:
            job = self.read(ticket)
            if job is None or (expect and job.get("state") != expect):
                return None
            job.update(change)
            if change.get("state") == "queued":
                job.pop("lane", None)
                job.pop("lane_reason", None)
            return store_job(self.ports, self.q, ticket, job)
        finally:
            self.ports.files.unlock(fd)

    def _lock(self, waiting, bound):
        path = self.q / ".lock"
        lock = self.ports.files.lock
        if waiting is None or (bound is not None and bound <= 0):
            return lock(path, timeout=bound)
        if (token := lock(path, timeout=0)) is not None:
            return token

        def beat():
            with contextlib.suppress(Exception):
                waiting()  # A failed heartbeat cannot abort the waiting writer.

        # Keep our place among blocking flock waiters throughout the wait, even during a slow beat.
        with self.ports.clock.periodic(max(tick_seconds(self.ports.env), 0.001), beat):
            return lock(path, timeout=bound)
