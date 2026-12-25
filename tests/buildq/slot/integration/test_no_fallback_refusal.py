# codechi:test zit
import pytest

from dan.buildq.slot.always_refused import AlwaysRefused
from dan.buildq.slot.no_fallback_refusal import no_fallback_refusal


@pytest.mark.parametrize(
    ("state", "reason"),
    [
        (None, "queue unavailable; ARGV did not start"),
        ("queued", "queue unavailable; ARGV did not start"),
        (
            "done",
            "queue unavailable; ARGV did not start; job ticket-1 could not be withdrawn and is left for the runner to settle",
        ),
    ],
    ids=["no-job", "queued-job", "settled-job"],
)
def test_no_fallback_refusal(ports, world, state, reason):
    jf = None
    if state is not None:
        original = world.put("ticket-1", state=state)
        jf = world.q / "ticket-1.json"

    refusal = no_fallback_refusal(ports, jf, "queue unavailable")

    assert isinstance(refusal, AlwaysRefused)
    assert refusal.code == 7
    assert refusal.job_file == jf
    assert refusal.reason == reason
    if state == "queued":
        row = world.read("ticket-1")
        assert row["state"] == "broken"
        assert row["reason"] == "queue unavailable; ARGV did not start"
    elif state == "done":
        assert world.read("ticket-1") == original
