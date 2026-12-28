# codechi:test zut
import signal

import pytest
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.zone.run_stop_tree import stop_tree


@pytest.mark.parametrize("fails,duration,advance,denied,code,expected,exit_signal,lines", [
    pytest.param(False, 100, 0, False, 0, -15, signal.SIGTERM, 0, id="ps-ok"),
    pytest.param(True, 100, 0, False, 0, -15, signal.SIGTERM, 1, id="ps-fails-term-ends-root"),
    pytest.param(True, 1, 2, False, 3, 3, None, 1, id="ps-fails-root-gone"),
    pytest.param(True, 30, 0, True, 7, 7, None, 2, id="ps-fails-both-legs"),
])
def test_stop_tree(zone_ports, monkeypatch, capsys, fails, duration, advance, denied, code, expected, exit_signal, lines):
    p = zone_ports
    p.proc.programs["run"] = lambda call: (duration, Result(code))
    pid = p.proc.start_job(["run"], stream=False)
    p.clock.sleep(advance)
    if denied:
        p.proc.denied.add(pid)
    if fails:
        def fail_tree(pid, sig):
            raise ProcessError("ps timed out")
        monkeypatch.setattr(p.proc, "kill_tree", fail_tree)
    assert stop_tree(pid, 10, ports=p) == expected
    assert p.proc.processes[pid].exit_signal == exit_signal
    stderr = capsys.readouterr().err.splitlines()
    assert len(stderr) == lines
    assert all("ps timed out" in line and str(pid) in line for line in stderr)
