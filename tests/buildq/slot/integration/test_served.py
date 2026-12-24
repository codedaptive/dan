# codechi:test zit
import pytest

from dan.buildq.slot.served import Served
from dan.paths.env_name import env_name
from dan.testing.buildq import child


@pytest.mark.parametrize("ticket", [pytest.param("first", id="unstamped-live-queued-twin")])
def test_wait_if_joined(ports, world, ticket):
    ports.env[env_name("CODETEAM_BUILDQ_TICK")] = "0.1"
    pid = child(ports.proc, 0, 60)
    job = world.put(ticket, kind="slot", state="queued", pid=pid, submitted=None)
    path = world.q / f"{ticket}.json"
    world.write(path, job)
    assert pid != ports.pid and ports.proc.pid_alive(pid)
    ports.clock.call_later(.1, lambda: world.write(path, job | {"state": "done", "exit": 0}))
    try:
        replace = Served.wait_if_joined(ports, path, "cargo", ["build"])
    except Served:
        replace = False
    assert replace is True
