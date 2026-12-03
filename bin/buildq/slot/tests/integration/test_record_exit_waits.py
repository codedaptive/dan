import fcntl
import json
import threading

from buildq.slot.record_exit import record_exit


def test_record_exit_waits_for_queue_lock(tmp_path, monkeypatch):
    monkeypatch.setenv("CODETEAM_BUILDQ_LOCK_WAIT", "0")
    job_file = tmp_path / "T.json"
    job_file.write_text(json.dumps({"ticket": "T", "state": "running", "env": {}}))
    started = threading.Event()

    def record():
        started.set()
        record_exit(job_file, 3)

    with (tmp_path / ".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        thread = threading.Thread(target=record, daemon=True)
        thread.start()
        try:
            assert started.wait(5)
            thread.join(0.2)
            assert thread.is_alive()
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)
            thread.join(5)
    assert not thread.is_alive()
    saved = json.loads(job_file.read_text())
    assert (saved["state"], saved["exit"]) == ("done", 3)
