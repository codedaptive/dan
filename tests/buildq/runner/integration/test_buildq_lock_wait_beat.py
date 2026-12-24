# codechi:test zit
import json

import pytest
from dan.buildq.runner.runner import Runner
from dan.model.errors import LockStall
from dan.model.process import Result
from dan.paths.env_name import env_name
from dan.testing.buildq import locked


@pytest.fixture
def pending(ports, tmp_path):
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    ports.env.update({env_name("CODETEAM_BUILDQ_TICK"): "0.05", env_name("CODETEAM_BUILDQ_LOCK_WAIT"): "0.5"})
    job = q / "ticket.json"
    ports.proc.programs["cargo"] = lambda call: (60, Result(0))
    pid = ports.proc.start_job(["cargo"])
    ports.files.write_atomic(job, json.dumps({"ticket": "ticket", "kind": "slot", "class": "dev",
        "state": "queued", "key": "one pkg", "command": [], "submitted": ports.clock.now(),
        "tool": "cargo", "pid": pid, "worktree": str(tmp_path)}))
    return Runner(ports, q, tmp_path / "queue.toml"), tmp_path / "queue-runner.json", job


def test_tick_beats_while_waiting_for_queue_lock(ports, pending):
    runner, beat, job = pending
    lock = ports.files.lock(runner.q / ".lock")
    beats = []
    for delay in (.02, .08):
        ports.clock.call_later(delay, lambda: beats.append(json.loads(ports.files.read_text(beat))["beat"]))
    ports.clock.call_later(.12, lambda: ports.files.unlock(lock))
    runner.tick()
    assert beats[1] > beats[0]
    assert json.loads(ports.files.read_text(job))["state"] == "running"


def test_tick_after_lock_stall_does_not_beat_while_waiting(ports, pending):
    runner, beat, _ = pending
    with locked(ports.files, runner.q / ".lock"):
        with pytest.raises(LockStall):
            runner.tick()
        first = json.loads(ports.files.read_text(beat))["beat"]
        with pytest.raises(LockStall):
            runner.tick()
        assert json.loads(ports.files.read_text(beat))["beat"] == first
