from __future__ import annotations

import fcntl
import os
from pathlib import Path

import codeteam_settled_env

from buildq.runner.atomic_write import atomic_write
from buildq.runner.read_json import read_json
from buildq.runner.well_formed import well_formed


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

    def update(self, ticket: str, change: dict, expect: str | None = None) -> dict | None:
        """Read the job fresh, apply change, write it, all under Q/.lock; None when the job is gone or no longer in
        state `expect`. A job the change leaves settled is written and returned with env `{}` (D560)."""
        fd = os.open(self.q / ".lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            job = self.read(ticket)
            if job is None or (expect and job.get("state") != expect):
                return None
            job.update(change)
            job = codeteam_settled_env.settled_env(job)
            atomic_write(self.q / f"{ticket}.json", job, 0o600)
            return job
        finally:
            os.close(fd)
