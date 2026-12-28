# codechi:test zut
import signal

import pytest
from dan.model.errors import ProcessError
from dan.model.process import Result
from dan.zone.run_stop_tree import stop_tree


@pytest.mark.parametrize("mode,duration,code,denied,expected,exit_signal,fault,signals", [
    pytest.param("ps-ok", 100, 0, False, -15, signal.SIGTERM, False, [], id="ps-ok"),
    pytest.param("ps-fails", 30, 7, True, 7, None, False, [signal.SIGTERM, signal.SIGKILL],
                 id="ps-fails-both-legs"),
    pytest.param("kill-fault", 100, 0, False, None, None, True, [signal.SIGTERM], id="kill-fault"),
])
def test_stop_tree(zone_ports, monkeypatch, capsys, mode, duration, code, denied, expected, exit_signal, fault, signals):
    p = zone_ports
    p.proc.programs["run"] = lambda call: (duration, Result(code))
    pid = p.proc.start_job(["run"], stream=False)
    if denied:
        p.proc.denied.add(pid)
    calls = []
    if mode != "ps-ok":
        def kill_tree(root, sig):
            calls.append((root, sig))
            if mode == "kill-fault":
                raise ProcessError("kill fault")
            if root not in p.proc.denied:
                p.proc.signal(root, sig)
        monkeypatch.setattr(p.proc, "kill_tree", kill_tree)
    caught = None
    result = None
    try:
        result = stop_tree(pid, 10, ports=p)
    except ProcessError as error:
        caught = error
    assert isinstance(caught, ProcessError) == fault
    assert result == expected
    assert p.proc.processes[pid].exit_signal == exit_signal
    assert calls == [(pid, sig) for sig in signals]
    assert capsys.readouterr().err == ""
