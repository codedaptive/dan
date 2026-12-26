# codechi:test zit
import json

import pytest

from dan.buildq.slot.record_exit import record_exit
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("cause,elapsed,reason,minutes", [
    pytest.param("held", 5, "lock-wait: gave up waiting for Q/.lock", 0.08333333333333333, id="wait-expired"),
    pytest.param("open", 0, "lock-wait: could not take Q/.lock", 0, id="cannot-open"),
])
def test_record_exit_waits_for_queue_lock(ports, tmp_path, cause, elapsed, reason, minutes):
    ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "5"
    path = tmp_path / "T.json"
    ports.files.write_atomic(path, json.dumps({"ticket": "T", "state": "running", "env": {}}))
    if cause == "held":
        lock = ports.files.lock(tmp_path / ".lock")
        ports.clock.call_later(10, lambda: ports.files.unlock(lock))
    else:
        ports.files.ensure_folder(tmp_path / ".lock")

    record_exit(ports, path, 3)

    assert ports.clock.monotonic() == elapsed
    assert json.loads(ports.files.read_text(path))["state"] == "running"
    lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
    assert len(lines) == 1
    fault = json.loads(lines[0])
    assert fault["reason"].startswith(reason)
    assert fault["minutes_lost"] == minutes
    assert fault["folder"] == str(ports.cwd)
