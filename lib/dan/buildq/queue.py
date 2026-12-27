from __future__ import annotations

import contextlib
import json
from pathlib import Path
from typing import TYPE_CHECKING

from dan.buildq.lock_wait_seconds import lock_wait_seconds
from dan.buildq.read_json import read_json
from dan.buildq.runner.claimed_tickets import claimed_tickets
from dan.buildq.runner.job_env_keep import job_env_keep
from dan.buildq.runner.job_env_patterns import job_env_patterns
from dan.buildq.tick_seconds import tick_seconds
from dan.buildq.well_formed import well_formed
from dan.model.errors import LockStall

if TYPE_CHECKING:
    from collections.abc import Callable

    from dan.buildq.dependencies import Ports

NO_TICKET = "(none)"


def _bounded_take(ports, ticket, take):
    bound = lock_wait_seconds(ports.env)
    try:
        token = take(bound)
    except OSError as error:
        raise LockStall(ticket, bound, cause=error) from error
    if token is None:
        raise LockStall(ticket, bound)
    return token


@contextlib.contextmanager
def queue_lock(ports, q, ticket=None):
    """Q/.lock, held only for one read-modify-write of job `ticket`, never across a wait or a build: the runner
    takes the same lock for its own edits. The wait is bounded by CODETEAM_BUILDQ_LOCK_WAIT seconds: when it gives
    up, LockStall is raised and the body never runs. When Q/.lock cannot be taken at all, LockStall is raised with
    that error as its cause."""
    token = _bounded_take(ports, NO_TICKET if ticket is None else ticket,
                          lambda bound: ports.files.lock(q / ".lock", timeout=bound))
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
        self.claims: set[str] = set()

    def read(self, ticket: str):
        return read_json(self.ports.files, self.q / f"{ticket}.json")

    def all(self) -> list[dict]:
        """Every well-formed job; a file that is not JSON, or lacks a key the runner indexes, is skipped."""
        listing = self.ports.files.list_folder(self.q)
        self.claims = claimed_tickets(listing)
        names = sorted(n for n in listing if n.endswith(".json") and not n.startswith("."))
        jobs = ((n[:-len(".json")], self.read(n[:-len(".json")])) for n in names)
        return [job for name, job in jobs if well_formed(job, name)]

    def update(self, ticket: str, change: dict, expect: str | None = None, *,
               waiting: Callable[[], None] | None = None) -> dict | None:
        """Read the job fresh, apply change, write it, all under Q/.lock; None when the job is gone or no longer in
        state `expect`. A job the change leaves settled is written and returned with env `{}` (D560). While another
        process holds Q/.lock, `waiting` (the runner's heartbeat) is called every CODETEAM_BUILDQ_TICK seconds. The
        wait is bounded by CODETEAM_BUILDQ_LOCK_WAIT seconds: when it gives up, nothing is written and LockStall is
        raised. When Q/.lock cannot be taken at all (opening it or a flock on it fails, the waiting helper's
        included), nothing is written and LockStall is raised with that error as its cause."""
        fd = _bounded_take(self.ports, ticket, lambda bound: self._lock(waiting, bound))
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
        if waiting is None or bound <= 0:
            return lock(path, timeout=bound)
        if (token := lock(path, timeout=0)) is not None:
            return token

        def beat():
            with contextlib.suppress(Exception):
                waiting()

        with self.ports.clock.periodic(max(tick_seconds(self.ports.env), 0.001), beat):
            return lock(path, timeout=bound)
