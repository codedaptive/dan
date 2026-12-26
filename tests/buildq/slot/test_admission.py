# codechi:test zut
import pytest

from dan.buildq.slot.admission import wait_in_queue
from dan.model.errors import QueueUnavailable


@pytest.mark.parametrize("beat", [
    pytest.param(float("nan"), id="nan"),
    pytest.param(float("inf"), id="inf"),
])
def test_wait_in_queue_unreadable_beat_is_stale(world, beat):
    ports = world.ports
    world.write(world.beat, {"beat": beat})
    world.put("queued")
    now = ports.clock.now()
    with pytest.raises(Exception) as caught:
        wait_in_queue(ports, world.q, world.q / "queued.json", now - 1, deadline=now + 2)
    assert type(caught.value) is QueueUnavailable
    assert "quiet" in str(caught.value)
