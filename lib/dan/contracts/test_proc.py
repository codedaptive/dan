# codechi:test zit
"""Process promises shared by the local and simulated program runners."""
import os
import signal
import sys
from pathlib import Path

import pytest

from dan.model.errors import ProcessError
from dan.model.process import Result


def test_failures(processes):
    for run in (processes.proc.run, processes.proc.spawn_detached):
        with pytest.raises(ProcessError):
            run([processes.folder + "/absent"])
    with pytest.raises(ProcessError) as failure:
        processes.proc.run([processes.sleep, "5"], timeout=.03)
    assert failure.value.timeout == .03


@pytest.mark.parametrize("operation", ["signal", "deadline"])
def test_missing_platform_signals(processes, monkeypatch, operation):
    proc = processes.proc
    if operation == "signal":
        pid = proc.start_job(processes.hold, stream=False)
        processes.children.append(pid)
    with monkeypatch.context() as signals:
        if not processes.real:
            signals.delattr(signal, "SIGKILL", raising=False)
            signals.delattr(signal, "SIGHUP", raising=False)
        if operation == "signal":
            proc.signal(pid, signal.SIGTERM)
        else:
            with pytest.raises(ProcessError) as failure:
                proc.run(processes.hold, timeout=0.2)
            assert failure.value.timeout == 0.2
    if operation == "signal":
        processes.await_exit(pid)
        assert not proc.pid_alive(pid)


@pytest.mark.skipif(os.name == "nt", reason="POSIX process groups")
@pytest.mark.parametrize("options,leads_group", [({}, False), ({"new_group": True}, True)])
def test_start_job_group(processes, options, leads_group):
    proc = processes.proc
    pid = proc.start_job(processes.hold, stream=False, **options)
    processes.children.append(pid)
    if leads_group:
        proc.signal(pid, signal.SIGTERM, group=True)
        processes.await_exit(pid)
        assert not proc.pid_alive(pid)
    else:
        with pytest.raises(ProcessError):
            proc.signal(pid, signal.SIGTERM, group=True)
        assert proc.pid_alive(pid)


def test_detached(processes):
    words = [processes.echo, "one", "0"]
    args = {"cwd": processes.folder, "env": {"KEY": "two"}, "log": processes.log}
    assert processes.proc.run(words, **args) == Result(0)
    pid = processes.proc.spawn_detached(words, **args)
    processes.children.append(pid)
    processes.await_exit(pid)
    assert processes.read_log() == (processes.folder + "\ntwo\none\ndiagnostic\n").encode() * 2


@pytest.mark.parametrize("handed", [True, False], ids=["handed", "not-handed"])
def test_detached_lock_handover(processes, handed):
    import sys

    if processes.real and handed and sys.platform == "win32":
        pytest.skip("Windows lock hand-over to a child is undecided (spawn-lock-handover): the adapter refuses lock= there")
    files = processes.files
    proc = processes.proc
    path = Path(processes.folder) / "handover.lock"
    token = files.lock(path)
    assert token is not None
    pid = proc.spawn_detached(processes.hold, lock=token if handed else None)
    processes.children.append(pid)
    files.unlock(token)
    probe = files.lock(path, timeout=0)
    if handed:
        assert probe is None
        proc.signal(pid, signal.SIGTERM)
        processes.await_exit(pid)
        probe = files.lock(path, timeout=5)
    assert probe is not None
    files.unlock(probe)


def test_whole_job_output(processes):
    proc = processes.proc
    pid = proc.start_job([processes.echo, "a\rb\r\nc", "9"], cwd=processes.folder, env={"KEY": "x"})
    assert proc.read_output(pid) == processes.folder.encode() + b"\nx\na\rb\r\nc\ndiagnostic\n"
    assert proc.wait(pid) == 9
    with pytest.raises(ProcessError):
        proc.read_output(pid)
    with pytest.raises(ProcessError):
        proc.read_line(pid)


def test_supervised(processes):
    pid = processes.proc.start_job([processes.echo, "line", "9"], cwd=processes.folder, env={"KEY": "x"}, new_session=True)
    processes.children.append(pid)
    lines = list(iter(lambda: processes.proc.read_line(pid), b""))
    assert lines == [processes.folder.encode() + b"\n", b"x\n", b"line\n", b"diagnostic\n"]
    assert processes.proc.wait(pid) == 9
    with pytest.raises(ProcessError):
        processes.proc.wait(pid)
    pid = processes.proc.start_job([processes.sleep, "60"], stream=False)
    processes.children.append(pid)
    assert processes.proc.wait(pid, timeout=.01) is None
    assert processes.proc.pid_alive(pid)
    with pytest.raises(ProcessError):
        processes.proc.read_line(pid)
    processes.proc.signal(pid, signal.SIGTERM)
    assert processes.proc.wait(pid) == -signal.SIGTERM


def test_signals(processes):
    for group in (True, False):
        pid = processes.proc.spawn_detached([processes.sleep, "60"], cwd=processes.folder)
        processes.children.append(pid)
        assert processes.proc.pid_alive(pid)
        cpu = processes.proc.cpu_seconds(pid)
        assert cpu is None or cpu >= 0
        birth = processes.proc.birth(pid)
        if birth is not None:
            assert len(birth.split(".")[1]) == 6
            assert not processes.proc.pid_alive(pid, started=float(birth) - 1)
        processes.proc.signal(pid, signal.SIGTERM, group=group)
        processes.await_exit(pid)
        assert not processes.proc.pid_alive(pid)
        assert processes.proc.cpu_seconds(pid) is None
    for bad in (0, -1):
        assert not processes.proc.pid_alive(bad)
        assert processes.proc.birth(bad) is None
        with pytest.raises(ProcessError):
            processes.proc.signal(bad, signal.SIGTERM)
        with pytest.raises(ProcessError):
            processes.proc.kill_tree(bad, signal.SIGTERM)
        with pytest.raises(ProcessError):
            processes.proc.descendants(bad)


@pytest.mark.parametrize("alive", [True, False])
def test_command(processes, alive):
    pid = processes.marked()
    if not alive:
        processes.proc.signal(pid, signal.SIGTERM)
        processes.await_exit(pid)
    command = processes.proc.command(pid)
    if alive:
        assert command is not None
        assert processes.folder in command
    else:
        assert command is None


@pytest.mark.parametrize("logged", [True, False])
def test_drain_after_exit(processes, logged):
    log = processes.log if logged else None
    pid = processes.proc.start_job([processes.echo, "line", "9"], cwd=processes.folder, env={"KEY": "x"}, log=log)
    processes.children.append(pid)
    assert processes.proc.wait(pid) == 9
    output = processes.read_log() if logged else b"".join(iter(lambda: processes.proc.read_line(pid), b""))
    assert output == (processes.folder + "\nx\nline\ndiagnostic\n").encode()


def test_background_output(processes):
    pid = processes.proc.start_job([processes.echo, "line", "9"], cwd=processes.folder, env={"KEY": "x"})
    processes.children.append(pid)
    lines = []
    join = processes.proc.pump_lines(pid, lines.append)
    assert processes.proc.wait(pid) == 9
    join(5)
    assert lines == [processes.folder.encode() + b"\n", b"x\n", b"line\n", b"diagnostic\n"]


def test_term_scope(processes):
    previous = processes.handler()
    with pytest.raises(KeyboardInterrupt):
        with processes.proc.interrupt_on_term():
            assert processes.handler() != previous
            processes.terminate()
    assert processes.handler() == previous


@pytest.mark.parametrize("background", [True, False])
def test_stream_newlines(processes, background):
    pid = processes.proc.start_job([processes.echo, "first\rsecond\r\nthird", "9"],
                                   cwd=processes.folder, env={"KEY": "k"})
    processes.children.append(pid)
    if background:
        lines = []
        join = processes.proc.pump_lines(pid, lines.append)
        join(5)
    else:
        lines = list(iter(lambda: processes.proc.read_line(pid), b""))
    assert processes.proc.wait(pid) == 9
    assert lines == [processes.folder.encode() + b"\n", b"k\n", b"first\n", b"second\n", b"third\n", b"diagnostic\n"]


def test_watch_separates_streams(processes):
    proc = processes.proc
    pid = proc.start_job([processes.echo, "hello", "9"], cwd=processes.folder, env={"KEY": "x"}, watch=True)
    processes.children.append(pid)
    output = {1: b"", 2: b""}
    try:
        for _ in range(100):
            more, chunks = proc.pump(pid, .1)
            for channel, data in chunks:
                output[channel] += data
            if not more:
                break
        assert not more
    finally:
        proc.close_output(pid)
    assert output == {1: (processes.folder + "\nx\nhello\n").encode(), 2: b"diagnostic\n"}
    assert proc.wait(pid) == 9


def test_supervised_log(processes):
    pid = processes.proc.start_job([processes.echo, "line", "9"], cwd=processes.folder,
                                   env={"KEY": "x"}, new_session=True, stream=False, log=processes.log)
    processes.children.append(pid)
    assert processes.proc.wait(pid) == 9
    assert processes.log_mode() == 0o600
    assert processes.read_log() == (processes.folder + "\nx\nline\ndiagnostic\n").encode()


def test_supervised_priority(priority_processes):
    case = priority_processes
    pid = case.proc.start_job(case.priority, nice=19)
    case.children.append(pid)
    assert case.proc.read_line(pid) == b"19\n"
    assert case.proc.wait(pid) == 0


def test_birth_matches_libproc(mac_births):
    proc, expected = mac_births
    assert len(expected) == 2
    for pid, token in expected.items():
        assert proc.birth(pid) == token


def test_birth_matches_procfs(linux_births):
    proc, expected = linux_births
    assert len(expected) == 2
    for pid, token in expected.items():
        assert proc.birth(pid) == token
        assert proc.birth(pid) == token


def test_capture(processes):
    words = [processes.echo, "quoted *", "9"]
    result = processes.proc.capture(words, cwd=processes.folder, env={"KEY": "set"})
    assert result.returncode == 9
    assert result.stdout == processes.folder + "\nset\nquoted *\n"
    assert result.stderr == "diagnostic\n"
    with pytest.raises(FileNotFoundError):
        processes.proc.capture([processes.folder + "/absent"])


def test_checked_command(processes):
    assert processes.proc.checked([processes.sleep, "0"]) is None
    argv = [processes.echo, "quoted *", "9"]
    with pytest.raises(processes.checked_error) as error:
        processes.proc.checked(argv, env={"KEY": "value"})
    assert error.value.returncode == 9
    assert error.value.cmd == argv


@pytest.mark.parametrize("signal_name,exit_code", [("SIGINT", 3), ("SIGTERM", 15)])
def test_windows_signal_started_group(console_adapter, signal_name, exit_code):
    script = ("import signal, sys, time\n"
              "signal.signal(signal.SIGBREAK, lambda *a: sys.exit(3))\n"
              "print('ready', flush=True)\n"
              "while True: time.sleep(0.05)\n")
    proc = console_adapter
    pid = proc.start_job([sys.executable, "-c", script], new_group=True)
    try:
        assert proc.read_line(pid) == b"ready\n"
        proc.signal(pid, getattr(signal, signal_name))
        assert proc.wait(pid, timeout=10) == exit_code
    finally:
        if proc.pid_alive(pid):
            proc.signal(pid, signal.SIGTERM)
            proc.wait(pid, timeout=10)
