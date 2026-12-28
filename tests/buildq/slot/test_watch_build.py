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
    assert ports.proc.processes[pid].invocation.stdin_null is True
    assert code == expected
    if held:
        assert ports.proc.processes[pid].exit_signal == signal.SIGTERM
    else:
        assert ports.proc.processes[pid].invocation.new_group is True


@pytest.mark.parametrize("name", [
    pytest.param("SIGKILL", id="sigkill-present", marks=pytest.mark.skipif(
        not hasattr(signal, "SIGKILL"), reason="this platform's signal module has no SIGKILL")),
    pytest.param("SIGTERM", id="no-sigkill"),
])
def test_watch_build_hang_kill(ports, monkeypatch, name):
    if name != "SIGKILL":
        monkeypatch.setattr("dan.model.kill_signal.platform_signals",
                            lambda *names: [getattr(signal, name) for name in names if name != "SIGKILL"])
    expected = getattr(signal, name)
    ports.env["CODETEAM_XCODEBUILD_SILENCE"] = "2"
    ports.proc.programs["tool"] = lambda call: (300, Result(0))
    ports.proc.programs["ps"] = lambda call: (0, Result(0, b"100 1 00:00.00\n" if "time=" in call.argv[-1] else b"100 1\n"))
    sent, send = [], ports.proc.signal

    def record(pid, sig, *, group=False):
        sent.append((pid, sig))
        if sig != signal.SIGTERM:
            send(pid, sig, group=group)

    monkeypatch.setattr(ports.proc, "signal", record)
    code = watch_build(ports, ForwardSignals(ports), "tool", [])
    pid = next(pid for pid, child in ports.proc.processes.items() if child.invocation.argv[0] == "tool")
    assert [sig for target, sig in sent if target == pid] == [signal.SIGTERM, expected]
    assert code == 124
