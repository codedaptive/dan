# codechi:test zit
import json

from dan.buildq.slot.record_exit import record_exit
from dan.paths.env_name import env_name


def test_record_exit_waits_for_queue_lock(ports, tmp_path):
    ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "0"
    path = tmp_path / "T.json"
    ports.files.write_atomic(path, json.dumps({"ticket": "T", "state": "running", "env": {}}))
    lock = ports.files.lock(tmp_path / ".lock")

    def release():
        assert ports.files.lock(tmp_path / ".lock", timeout=0) is None
        assert json.loads(ports.files.read_text(path))["state"] == "running"
        ports.files.unlock(lock)

    ports.clock.call_later(10, release)
    record_exit(ports, path, 3)
    assert ports.clock.monotonic() == 10
    available = ports.files.lock(tmp_path / ".lock", timeout=0)
    assert available is not None
    ports.files.unlock(available)
    saved = json.loads(ports.files.read_text(path))
    assert (saved["state"], saved["exit"]) == ("done", 3)
