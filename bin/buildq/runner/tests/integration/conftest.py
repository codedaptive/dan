"""The integration tests' scratch queue: an idle load file, the Q folder under tmp_path, a writer of a queued
slot job, and a writer of two queued run jobs on a blocking tool."""
import json
import os
import sys
import time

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
    its keyword fields replace or add to the defaults, and it returns the job file. Its submitter is this test's own
    process, stamped as a client stamps it, after that process started, so pid_alive(pid, started=submitted) holds."""
    monkeypatch.setenv("CODETEAM_BUILDQ_TICK", "0.05")

    def write(**fields):
        job = scratch_queue / "ticket.json"
        job.write_text(json.dumps({"ticket": "ticket", "kind": "slot", "class": "dev", "state": "queued",
                                   "key": "one pkg", "command": [], "submitted": time.time(), "cost": 1,
                                   "tool": "cargo", "pid": os.getpid(), "worktree": str(tmp_path)} | fields))
        return job

    return write


@pytest.fixture
def lane_jobs(scratch_queue, tmp_path):
    """Writer of a worktree, queue.toml, a tool blocking on tmp_path/"release", and run jobs job-0 and job-1 (keyed
    "lane runtime" and second_key); returns (queue, queue.toml, release)."""

    def write(second_key):
        worktree = tmp_path / "worktree"
        (worktree / "tests" / "integration").mkdir(parents=True)
        conf = tmp_path / "queue.toml"
        conf.write_text("budget = 6\n")
        release = tmp_path / "release"
        tool = tmp_path / "tool"
        tool.write_text(
            f"#!{sys.executable}\n"
            "import pathlib, sys, time\n"
            "started, release, finished = map(pathlib.Path, sys.argv[3:6])\n"
            "started.touch()\n"
            "while not release.exists():\n"
            "    time.sleep(0.05)\n"
            "finished.touch()\n"
        )
        tool.chmod(0o755)
        for index, key in enumerate(("lane runtime", second_key)):
            ticket = f"job-{index}"
            job = {
                "ticket": ticket, "kind": "run", "class": "pre", "state": "queued", "key": key,
                "command": [str(tmp_path / f"{ticket}.started"), str(release), str(tmp_path / f"{ticket}.finished")],
                "submitted": index + 1, "tool": str(tool), "env": {"PATH": os.environ.get("PATH", "")},
                "record": str(tmp_path / f"{ticket}.record"), "worktree": str(worktree),
            }
            (scratch_queue / f"{ticket}.json").write_text(json.dumps(job))
        return scratch_queue, conf, release

    return write
