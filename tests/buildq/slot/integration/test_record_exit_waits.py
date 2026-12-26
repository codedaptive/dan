# codechi:test zit
import json

from dan.buildq.slot.record_exit import record_exit
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


def test_record_exit_waits_for_queue_lock(ports, tmp_path):
    ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "5"
    path = tmp_path / "T.json"
    ports.files.write_atomic(path, json.dumps({"ticket": "T", "state": "running", "env": {}}))
    lock = ports.files.lock(tmp_path / ".lock")
    ports.clock.call_later(10, lambda: ports.files.unlock(lock))

    record_exit(ports, path, 3)

    assert ports.clock.monotonic() == 5
    assert json.loads(ports.files.read_text(path))["state"] == "running"
    lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
    assert len(lines) == 1
    assert "lock-wait" in lines[0]
    assert str(ports.cwd) in lines[0]
