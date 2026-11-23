import fcntl
import json
import os
import threading
import time


def test_tick_beats_while_waiting_for_queue_lock(buildq, tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_BUILDQ_TICK", "0.05")
    load = tmp_path / "load"
    load.write_text("x 0.0")
    monkeypatch.setenv("CODETEAM_BUILDQ_LOAD_FILE", str(load))
    q = tmp_path / "queue"
    q.mkdir()
    job = q / "ticket.json"
    job.write_text(json.dumps({"ticket": "ticket", "kind": "slot", "class": "dev", "state": "queued",
                               "key": "one pkg", "command": [], "submitted": 1, "cost": 1,
                               "tool": "cargo", "pid": os.getpid(), "worktree": str(tmp_path)}))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    beat = tmp_path / "queue-runner.json"
    with (q / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        tick = threading.Thread(target=runner.tick, daemon=True)
        tick.start()
        try:
            deadline = time.monotonic() + 30
            while not beat.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            assert beat.exists(), "runner did not write a heartbeat while the queue lock was held"
            first = json.loads(beat.read_text())["beat"]
            while json.loads(beat.read_text())["beat"] <= first and time.monotonic() < deadline:
                time.sleep(0.05)
            assert json.loads(beat.read_text())["beat"] > first, "the heartbeat did not advance while the lock was held"
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            tick.join(timeout=30)
    assert not tick.is_alive()
    assert json.loads(job.read_text())["state"] == "running"


def test_tick_after_raise_does_not_beat_while_waiting(buildq, tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_BUILDQ_TICK", "0.05")
    load = tmp_path / "load"
    load.write_text("x 0.0")
    monkeypatch.setenv("CODETEAM_BUILDQ_LOAD_FILE", str(load))
    q = tmp_path / "queue"
    q.mkdir()
    job = q / "ticket.json"
    warm = tmp_path / "warm.lock"
    job.write_text(json.dumps({"ticket": "ticket", "kind": "slot", "class": "dev", "state": "queued",
                               "key": "one pkg", "command": [], "submitted": 1, "cost": None,
                               "tool": "cargo", "pid": os.getpid(), "worktree": str(tmp_path),
                               "warm_lock": str(warm), "started": "bad"}))
    runner = buildq.Runner(q, tmp_path / "queue.toml")
    beat = tmp_path / "queue-runner.json"
    errors = []

    def tick():
        try:
            runner.tick()
        except Exception as error:
            errors.append(error)

    with warm.open("w") as warm_lock, (q / ".lock").open("w") as lock:
        fcntl.flock(warm_lock, fcntl.LOCK_EX)
        fcntl.flock(lock, fcntl.LOCK_EX)
        first = threading.Thread(target=tick, daemon=True)
        first.start()
        try:
            deadline = time.monotonic() + 30
            while not beat.exists() and time.monotonic() < deadline:
                time.sleep(0.05)
            assert beat.exists(), "first tick did not wait on the queue lock"
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            first.join(timeout=30)
        assert not first.is_alive()
        assert len(errors) == 1 and isinstance(errors[0], TypeError)
        old_beat = json.loads(beat.read_text())["beat"]
        queued = json.loads(job.read_text())
        assert queued["cost"] is not None
        queued["cost"] = None
        job.write_text(json.dumps(queued))
        fcntl.flock(lock, fcntl.LOCK_EX)
        second = threading.Thread(target=tick, daemon=True)
        second.start()
        try:
            time.sleep(1)
            assert second.is_alive(), "second tick did not wait on the queue lock"
            assert json.loads(beat.read_text())["beat"] == old_beat
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            second.join(timeout=30)
        assert not second.is_alive()
