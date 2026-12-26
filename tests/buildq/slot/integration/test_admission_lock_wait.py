# codechi:test zit
import json
from contextlib import nullcontext

import pytest

from dan.buildq.shared_running import SHARED_RUNNING
from dan.buildq.slot.admission import claim_fallback, write_job
from dan.buildq.slot.stamp_fingerprint import stamp_fingerprint
from dan.model.errors import LockStall
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize("call,raises", [
    pytest.param(lambda ports, q, jf: write_job(ports, q, "build", []), True, id="write-job"),
    pytest.param(lambda ports, q, jf: claim_fallback(ports, q, jf, "unavailable"), True, id="claim-fallback"),
    pytest.param(lambda ports, q, jf: stamp_fingerprint(ports, q, jf, next(iter(SHARED_RUNNING))),
                 False, id="stamp-fingerprint"),
])
def test_slot_writes_give_up_on_held_queue_lock(ports, tmp_path, call, raises):
    ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "5"
    q = tmp_path / "queue"
    ports.files.ensure_folder(q)
    jf = q / "T.json"
    job = {"ticket": "T", "state": "queued", "env": {}}
    ports.files.write_atomic(jf, json.dumps(job))
    lock = ports.files.lock(q / ".lock")
    ports.clock.call_later(10, lambda: ports.files.unlock(lock))

    with pytest.raises(LockStall) if raises else nullcontext():
        call(ports, q, jf)

    assert ports.clock.monotonic() == 5
    assert ports.files.glob(q, "*.json") == [jf]
    assert json.loads(ports.files.read_text(jf)) == job
    lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["reason"].startswith("lock-wait: gave up waiting for Q/.lock")
