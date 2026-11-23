import fcntl
import json
import os
import threading
import time


def test_tick_beats_while_waiting_for_queue_lock(buildq, tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_BUILDQ_TICK", "0.05")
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
