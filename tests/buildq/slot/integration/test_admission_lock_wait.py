# codechi:test zit
import json
from contextlib import nullcontext

import pytest

from dan.buildq.queue import NO_TICKET, queue_lock
from dan.buildq.shared_running import SHARED_RUNNING
from dan.buildq.slot.admission import claim_fallback, write_job
from dan.buildq.slot.lock_wait_fault import lock_wait_fault
from dan.buildq.slot.slot_name import SLOT
from dan.buildq.slot.stamp_fingerprint import stamp_fingerprint
from dan.model.errors import LockStall
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


def overwrite_under_queue_lock(ports, q, jf):
    with queue_lock(ports, q):
        ports.files.write_atomic(jf, json.dumps({"changed": True}))


def zone_tool_under_queue_lock(ports, q, jf):
    try:
        with queue_lock(ports, q):
            ports.files.write_atomic(jf, json.dumps({"changed": True}))
    except LockStall as error:
        lock_wait_fault(ports, error, tool="zone-tool", purpose="update the queue", outcome="the queue is unchanged")
        raise


@pytest.mark.parametrize("call,raises,faults,expected_tool", [
    pytest.param(lambda ports, q, jf: write_job(ports, q, "build", []), True, 1, SLOT, id="write-job"),
    pytest.param(lambda ports, q, jf: claim_fallback(ports, q, jf, "unavailable"), True, 1, SLOT, id="claim-fallback"),
    pytest.param(lambda ports, q, jf: stamp_fingerprint(ports, q, jf, next(iter(SHARED_RUNNING))),
                 False, 1, SLOT, id="stamp-fingerprint"),
    pytest.param(overwrite_under_queue_lock, True, 0, None, id="queue-lock"),
    pytest.param(zone_tool_under_queue_lock, True, 1, "zone-tool", id="zone-tool-fault"),
])
def test_slot_writes_give_up_on_held_queue_lock(ports, tmp_path, call, raises, faults, expected_tool):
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
    fault_log = fault_log_path(ports.home)
    lines = ports.files.read_text(fault_log).splitlines() if ports.files.exists(fault_log) else []
    assert len(lines) == faults
    if faults:
        assert json.loads(lines[0])["reason"].startswith("lock-wait: gave up waiting for Q/.lock")
        assert json.loads(lines[0])["tool"] == expected_tool


@pytest.mark.parametrize("kwargs,expected", [
    pytest.param({"job": {"worktree": "/worktrees/job"}}, "/worktrees/job", id="job-worktree"),
    pytest.param({}, None, id="no-job"),
])
def test_lock_wait_fault_folder(ports, kwargs, expected):
    lock_wait_fault(ports, LockStall("T", 5), **kwargs)
    lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0])["folder"] == (expected if expected is not None else str(ports.cwd))


@pytest.mark.parametrize("ticket,cause,expected", [
    pytest.param("T7", None, "lock-wait: gave up waiting for Q/.lock to update job T7 (ticket T7); the job is unchanged",
                 id="ticket"),
    pytest.param("T7", OSError("busy"),
                 "lock-wait: could not take Q/.lock to update job T7 (ticket T7); the job is unchanged", id="ticket-cause"),
    pytest.param(NO_TICKET, None, "lock-wait: gave up waiting for Q/.lock to update job T7; the job is unchanged",
                 id="no-ticket"),
])
def test_lock_wait_fault_ticket(ports, ticket, cause, expected):
    error = LockStall(ticket, 5, cause=cause)
    error.__cause__ = cause
    lock_wait_fault(ports, error, purpose="update job T7", outcome="the job is unchanged")
    lines = ports.files.read_text(fault_log_path(ports.home)).splitlines()
    assert [json.loads(line)["reason"] for line in lines] == [expected]
