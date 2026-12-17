# codechi:test zit
import signal

import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.testing.buildq import child


@pytest.mark.parametrize("before_start", [True, False])
def test_termination(ports, before_start):
    forward = ForwardSignals(ports)
    pid = child(ports.proc, 0, 60)
    if before_start:
        forward.receive(signal.SIGTERM, None)
        assert ports.proc.pid_alive(pid)
    forward.started(pid)
    if not before_start:
        forward.receive(signal.SIGTERM, None)
    assert ports.proc.wait(pid) == -signal.SIGTERM
    assert ports.clock.monotonic() == 0


def test_interrupt_is_delayed_once(ports):
    forward = ForwardSignals(ports)
    pid = child(ports.proc, 0, 60)
    forward.started(pid)
    forward.receive(signal.SIGINT, None)
    ports.clock.sleep(1)
    forward.receive(signal.SIGINT, None)
    forward.pass_on(ports.clock.monotonic())
    assert ports.proc.pid_alive(pid)
    assert forward.next_due(10) == 2
    ports.clock.sleep(1)
    forward.pass_on(ports.clock.monotonic())
    assert ports.proc.wait(pid) == -signal.SIGINT
    assert forward.next_due(10) == 10
