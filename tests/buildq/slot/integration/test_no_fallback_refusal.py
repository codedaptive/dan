# codechi:test zit
import json

import pytest

from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.no_fallback_refusal import no_fallback_refusal
from dan.paths.env_name import env_name
from dan.paths.fault_log import fault_log_path


@pytest.mark.parametrize(
    ("state", "reason", "locked"),
    [
        (None, "queue unavailable; ARGV did not start", False),
        ("queued", "queue unavailable; ARGV did not start", False),
        (
            "done",
            "queue unavailable; ARGV did not start; job ticket-1 could not be withdrawn and is left for the runner to settle",
            False,
        ),
        (
            "queued",
            "queue unavailable; ARGV did not start; job ticket-1 could not be withdrawn and is left for the runner to settle",
            True,
        ),
    ],
    ids=["no-job", "queued-job", "settled-job", "queued-lock-wait"],
)
def test_no_fallback_refusal(ports, world, state, reason, locked):
    jf = None
    if state is not None:
        original = world.put("ticket-1", state=state)
        jf = world.q / "ticket-1.json"
    if locked:
        ports.env[env_name("CODETEAM_BUILDQ_LOCK_WAIT")] = "5"
        lock = ports.files.lock(world.q / ".lock")
        ports.clock.call_later(10, lambda: ports.files.unlock(lock))

    refusal = no_fallback_refusal(ports, jf, "queue unavailable")

    assert isinstance(refusal, AlwaysRefused)
    assert refusal.code == 7
    assert refusal.job_file == jf
    assert refusal.reason == reason
    if locked:
        assert world.read("ticket-1") == original
        assert ports.files.exists(fault_log_path(ports.home))
        faults = ports.files.read_text(fault_log_path(ports.home)).splitlines()
        assert len(faults) == 1
        assert json.loads(faults[0])["reason"].startswith("lock-wait: gave up waiting for Q/.lock")
    elif state == "queued":
        row = world.read("ticket-1")
        assert row["state"] == "broken"
        assert row["reason"] == "queue unavailable; ARGV did not start"
    elif state == "done":
        assert world.read("ticket-1") == original
