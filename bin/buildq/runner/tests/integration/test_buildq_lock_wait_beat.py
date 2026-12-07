import fcntl
import json
import threading
import time

import pytest

from buildq.runner.lock_stall import LockStall


def wait_for(cond, thread, message):
    while not cond():
        if not thread.is_alive() and not cond():
            pytest.fail(message)
        time.sleep(0.05)


def test_tick_beats_while_waiting_for_queue_lock(buildq, tmp_path, scratch_queue, slot_job):
    q = scratch_queue
    job = slot_job()
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    beat = tmp_path / "queue-runner.json"
    with (q / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        tick = threading.Thread(target=runner.tick, daemon=True)
        tick.start()
        try:
            wait_for(beat.exists, tick, "tick returned without writing a heartbeat")
            first = json.loads(beat.read_text())["beat"]
            wait_for(lambda: json.loads(beat.read_text())["beat"] > first, tick, "tick returned before the heartbeat advanced")
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            tick.join()
    assert not tick.is_alive()
    assert json.loads(job.read_text())["state"] == "running"


def test_tick_after_lock_stall_does_not_beat_while_waiting(buildq, tmp_path, scratch_queue, slot_job, monkeypatch):
    monkeypatch.setenv("CODETEAM_BUILDQ_LOCK_WAIT", "0.5")
    q = scratch_queue
    slot_job(cost=None)
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    beat = tmp_path / "queue-runner.json"
    with (q / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        with pytest.raises(LockStall):
            runner.tick()
        first_beat = json.loads(beat.read_text())["beat"]
        with pytest.raises(LockStall):
            runner.tick()
        assert json.loads(beat.read_text())["beat"] == first_beat
        fcntl.flock(lock, fcntl.LOCK_UN)
