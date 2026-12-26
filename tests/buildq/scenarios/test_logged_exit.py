# codechi:test zut
import signal

import pytest

from dan.buildq.runner.logged_exit import logged_exit
from dan.buildq.runner.signal_latch import SignalLatch
from dan.model.process import Result
from dan.model.signal_interrupt import SignalInterrupt


SIGNALS = (signal.SIGINT, signal.SIGHUP, signal.SIGTERM)


@pytest.mark.parametrize(
    "body_signal, body_error, append_marker, expected_result, expects_system_exit, after_return, expected_text, line_ends, held_at_exit_line",
    [
        pytest.param(False, False, None, 0, False, False, "exit 0: once", True, True, id="once"),
        pytest.param(False, False, "exit 0:", 130, True, False, "exit 0: once", True, True, id="signal-after-exit-line"),
        pytest.param(False, False, None, 0, False, True, "exit 0: once", True, True, id="signal-after-return"),
        pytest.param(True, False, "exit: signal", 130, False, False, "exit: signal 2 SIGINT, sender unknown, ppid=none", True, False, id="second-signal-during-signal-exit"),
        pytest.param("catch", False, None, 0, False, False, "exit 0: caught 2", True, True, id="caught-signal-interrupt"),
        pytest.param(False, True, "exit: RuntimeError", 130, True, False, "exit: RuntimeError: boom", False, True, id="signal-after-error-line"),
    ],
)
def test_logged_exit(
    body_signal,
    body_error,
    append_marker,
    expected_result,
    expects_system_exit,
    after_return,
    expected_text,
    line_ends,
    held_at_exit_line,
    ports,
    world,
    monkeypatch,
):
    append = ports.files.append
    signalled = False
    blocked_at_exit = []

    def body():
        if body_signal == "catch":
            try:
                signal.raise_signal(signal.SIGINT)
            except SignalInterrupt as error:
                return f"caught {error.signum}"
        if body_signal:
            signal.raise_signal(signal.SIGINT)
        if body_error:
            raise RuntimeError("boom")
        return "once"

    def append_and_signal(path, data, **kwargs):
        nonlocal signalled
        if "exit 0:" in data or "exit: RuntimeError" in data:
            blocked_at_exit.append(set(ports.proc.blocked))
        append(path, data, **kwargs)
        if append_marker and not signalled and append_marker in data:
            signalled = True
            signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(ports.files, "append", append_and_signal)
    try:
        if expects_system_exit:
            with pytest.raises(SystemExit) as exit_error:
                logged_exit(ports, world.q, body)
            assert exit_error.value.code == expected_result
        else:
            assert logged_exit(ports, world.q, body) == expected_result
            if after_return:
                with pytest.raises(SystemExit) as exit_error:
                    signal.raise_signal(signal.SIGINT)
                assert exit_error.value.code == 130
    except (KeyboardInterrupt, SystemExit) as error:
        pytest.fail(f"signal escaped logged_exit: {type(error).__name__}: {error}")

    lines = ports.files.read_text(world.q.parent / "buildq-runner.log").splitlines()
    assert len(lines) == 1
    if line_ends:
        assert lines[0].endswith(expected_text)
    else:
        assert expected_text in lines[0]
    if held_at_exit_line:
        assert len(blocked_at_exit) == 1
        assert set(SIGNALS) <= blocked_at_exit[0]
    for signum in SIGNALS:
        assert isinstance(signal.getsignal(signum), SignalLatch)


def test_logged_exit_second_signal_uses_runner_parent(ports, world, monkeypatch):
    ports.proc.programs["runner"] = lambda call: (60, Result(0))
    pid = ports.proc.spawn_detached(["runner"])
    ports.pid = pid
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
    assert asked == [pid]
    lines = ports.files.read_text(world.q.parent / "buildq-runner.log").splitlines()
    assert len(lines) == 1
    assert lines[0].endswith(", sender unknown, ppid=1")
