# codechi:test zut
import signal

import pytest

from dan.buildq.slot.forward_signals import ForwardSignals
from dan.buildq.slot.watch_build import watch_build
from dan.model.errors import ProcessError
from dan.model.process import Result


@pytest.mark.parametrize("method, expected_lines", [
    pytest.param("descendants", ["buildq: watch_build descendants: pid 100: ps timed out",
                                 "buildq: watch_build kill_tree: pid 100: ps timed out"], id="descendants"),
    pytest.param("kill_tree", ["buildq: watch_build kill_tree: pid 100: ps timed out"], id="kill_tree"),
])
def test_watch_build_ps_timeout(ports, monkeypatch, capsys, method, expected_lines):
    def timed_out(*args):
        raise ProcessError("ps timed out", timeout=10)

    ports.env["CODETEAM_XCODEBUILD_SILENCE"] = "2"
    ports.proc.programs["xcodebuild"] = lambda call: (300, Result(0))
    ports.proc.programs["ps"] = lambda call: (0, Result(0, b"100 1 00:00.00\n"))
    monkeypatch.setattr(ports.proc, method, timed_out)
    assert watch_build(ports, ForwardSignals(ports), "xcodebuild", ["build"]) == 124
    assert not ports.proc.pid_alive(100)
    assert ports.proc.processes[100].exit_signal == signal.SIGTERM
    assert [line for line in capsys.readouterr().err.splitlines()
            if line.startswith("buildq: watch_build")] == expected_lines
