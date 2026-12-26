# codechi:test zut
import signal

import pytest

from dan.buildq.runner.logged_exit import logged_exit
from dan.buildq.runner.runner_log import runner_log
from dan.model.process import Result


def wrong_signal_exit(other):
    def run(ports, q, error):
        sig = signal.Signals(getattr(error, "signum", signal.SIGTERM))
        ppid = ports.proc.ppid(other)
        runner_log(ports, q, f"exit: signal {sig.value} {sig.name}, sender unknown, ppid={'none' if ppid is None else ppid}")
        return 128 + sig
    return run


@pytest.mark.parametrize("new_row", [pytest.param(False, id="old-row"), pytest.param(True, id="new-row")])
def test_mutant(ports, world, monkeypatch, new_row):
    ports.proc.programs["runner"] = lambda call: (60, Result(0))
    pid = ports.proc.spawn_detached(["runner"])
    other = ports.proc.spawn_detached(["runner"])
    assert other != pid and ports.proc.pid_alive(other)
    ports.pid = pid
    monkeypatch.setattr("dan.buildq.runner.logged_exit.signal_exit", wrong_signal_exit(other))
    append = ports.files.append
    signalled = False

    def body():
        signal.raise_signal(signal.SIGINT)

    def append_and_signal(path, data, **kwargs):
        nonlocal signalled
        append(path, data, **kwargs)
        if not signalled and "exit: signal" in data:
            signalled = True
            signal.raise_signal(signal.SIGINT)

    ppid = ports.proc.ppid
    asked = []

    def recorded_ppid(asked_pid):
        asked.append(asked_pid)
        return ppid(asked_pid)

    monkeypatch.setattr(ports.files, "append", append_and_signal)
    monkeypatch.setattr(ports.proc, "ppid", recorded_ppid)
    assert logged_exit(ports, world.q, body) == 130
    if new_row:
        assert asked == [pid]
    lines = ports.files.read_text(world.q.parent / "buildq-runner.log").splitlines()
    assert len(lines) == 1
    assert lines[0].endswith(", sender unknown, ppid=1")
