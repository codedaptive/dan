# codechi:test zit
"""Compatibility with main 272e58ae986b0b11805725ad88d9ff97d01f35d2.

The fixture was written by that revision's codeteam-slot write_job, queue_lock and
store_job with fixed time, git root, suffix, session and pid. The three companion
files came from the same revision's Runner.write_heartbeat, Runner.log_holds
and History.append with the inputs in test_main_runner_files.
"""
import json
from datetime import timedelta, timezone
from functools import partial
from pathlib import Path

import pytest
from dan.buildq.queue import Queue
from dan.buildq.runner.constants import SHARES
from dan.buildq.runner.guard import Guard
from dan.buildq.runner.runner import Runner
from dan.buildq.slot.admission import write_job
from dan.buildq.warm_held import warm_held
from dan.model.errors import LockStall
from dan.model.queue import Config
from dan.testing.buildq import locked
from dan.timefmt.stamp import stamp
from dan.paths.env_name import env_name


FIXTURES = Path(__file__).parents[2] / "fixtures"
SLOT = FIXTURES / "20261213-060000-abc123.json"


def test_main_queue(ports, tmp_path):
    source = SLOT
    data = source.read_bytes()
    row = json.loads(data)
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    ports.files.write_atomic(q / source.name, data, mode=0o600)
    queue = Queue(ports, q)
    assert queue.all() == [row]
    ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "0"
    with locked(ports.files, q / ".lock"):
        with pytest.raises(LockStall):
            queue.update(source.stem, {"state": "running"})
        assert ports.files.read_bytes(q / source.name) == data
    assert queue.update(source.stem, {"state": "done"}, expect="running") is None
    assert ports.files.read_bytes(q / source.name) == data
    ports.cwd = Path(row["worktree"])
    ports.git.init(str(ports.cwd))
    ports.clock.wall_ns = 1797163200250000000
    ports.env[env_name("CODETEAM_SESSION")] = "sample"
    local_stamp = partial(stamp, zone=timezone(timedelta(hours=-6)))
    written, _ = write_job(ports, tmp_path / "new", "cargo", ["build", "--package", "app"], format_stamp=local_stamp)
    assert written.name == source.name
    assert ports.files.read_bytes(written) == data.replace(b'"session"', b'"source": "manual", "zone": null, "session"')
    assert ports.files.info(written.parent).mode == 0o700
    assert ports.files.info(written).mode == 0o600
    assert ports.files.info(written.parent / ".lock").mode == 0o600


def test_unbounded_writer_keeps_beating(ports, tmp_path):
    ports.env.update({env_name("CODETEAM_BUILDQ_TICK"): "1", env_name("CODETEAM_BUILDQ_LOCK_WAIT"): "0"})
    path = tmp_path / "ticket.json"
    ports.files.write_atomic(path, '{"ticket":"ticket","state":"running","env":{}}')
    token = ports.files.lock(tmp_path / ".lock")
    ports.clock.call_later(2.5, lambda: ports.files.unlock(token))
    beats = []
    queue = Queue(ports, tmp_path)
    saved = queue.update("ticket", {"state": "done"}, expect="running", bounded=False,
                         waiting=lambda: beats.append(ports.clock.monotonic()))
    assert beats == [0, 1, 2]
    assert saved == queue.read("ticket") and saved["state"] == "done"
    assert ports.files.info(path).mode == 0o600


def test_existing_queue_keeps_its_mode(ports, tmp_path):
    q = tmp_path / "shared"
    ports.files.ensure_folder(q)
    ports.files.chmod(q, 0o750)
    row, _ = write_job(ports, q, "swift", ["test"])
    assert ports.files.info(q).mode == 0o750
    assert ports.files.info(row).mode == 0o600


def test_main_runner_files(ports, tmp_path):
    job = json.loads(SLOT.read_bytes())
    ports.pid = job["pid"]
    ports.clock.wall_ns = 1797163200250000000
    runner = Runner(ports, tmp_path / "queue", tmp_path / "queue.toml")
    runner.jobs[job["ticket"]] = job
    cfg = Config(budget=8, swap_max=0.9, retention_hours=24, slot_cost=1, shares=SHARES)
    guard = Guard(0.95, 0.9)
    runner.write_heartbeat(cfg, guard, [job])
    runner.log_holds(cfg, guard, partial(warm_held, ports.files), partial(ports.rules.job_port, files=ports.files))
    runner.history.append(job, {"cpu_seconds": 3.5, "seconds": 4}, ports.clock.now() + 4)
    for name in ("queue-runner.json", "buildq-holds.log", "queue-history.jsonl"):
        assert ports.files.read_bytes(tmp_path / name) == (FIXTURES / f"{name}.golden").read_bytes()
        assert ports.files.info(tmp_path / name).mode == 0o644
    assert runner.history.median_wall("slot cargo") == 4
