"""The integration tests' scratch queue: an idle load file, the Q folder under tmp_path, and a writer of a queued
slot job."""
import json
import os

import pytest


@pytest.fixture
def scratch_queue(tmp_path, monkeypatch):
    """tmp_path/"queue", made empty, with CODETEAM_BUILDQ_LOAD_FILE pointing at a load file reading "x 0.0"."""
    load = tmp_path / "load"
    load.write_text("x 0.0")
    monkeypatch.setenv("CODETEAM_BUILDQ_LOAD_FILE", str(load))
    q = tmp_path / "queue"
    q.mkdir()
    return q


@pytest.fixture
def slot_job(scratch_queue, tmp_path, monkeypatch):
    """Sets CODETEAM_BUILDQ_TICK to 0.05 and returns a writer of the queued slot job scratch_queue/"ticket.json":
    its keyword fields replace or add to the defaults, and it returns the job file."""
    monkeypatch.setenv("CODETEAM_BUILDQ_TICK", "0.05")

    def write(**fields):
        job = scratch_queue / "ticket.json"
        job.write_text(json.dumps({"ticket": "ticket", "kind": "slot", "class": "dev", "state": "queued",
                                   "key": "one pkg", "command": [], "submitted": 1, "cost": 1,
                                   "tool": "cargo", "pid": os.getpid(), "worktree": str(tmp_path)} | fields))
        return job

    return write
