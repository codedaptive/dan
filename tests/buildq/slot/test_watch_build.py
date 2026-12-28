# codechi:test zut
import signal

import pytest
from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.watch_build import watch_build
from dan.model.process import Result


@pytest.mark.parametrize("held, expected", [
    pytest.param(False, 7, id="new-group"),
    pytest.param(True, -signal.SIGTERM, id="same-adapter"),
])
def test_watch_build(ports, held, expected):
    ports.proc.programs["tool"] = lambda call: (0.1, Result(7))
    ports.proc.programs["ps"] = lambda call: (0, Result(0, b"100 1 00:00.00\n"))
    forward = ForwardSignals(ports)
    if held:
        forward.receive(signal.SIGTERM, None)
    code = watch_build(ports, forward, "tool", ["argument"])
    pid = next(pid for pid, child in ports.proc.processes.items() if child.invocation.argv[0] == "tool")
    assert code == expected
    if held:
        assert ports.proc.processes[pid].exit_signal == signal.SIGTERM
    else:
        assert ports.proc.processes[pid].invocation.new_group is True
