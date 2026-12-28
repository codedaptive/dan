# codechi:test zit
"""Process promises shared by the local and simulated program runners."""
import errno
import os
import signal
import subprocess
import sys
import time
from contextlib import nullcontext
from pathlib import Path

import pytest

from dan.model.errors import ProcessError
from dan.model.process import Result


@pytest.mark.parametrize("mode", [pytest.param("capture", id="capture"), pytest.param("stdout", id="stdout-log"),
                                  pytest.param("stderr", id="stderr-log"),
                                  pytest.param("large", id="large-round-trip")])
def test_run(processes, mode):
    words = [processes.echo, "not $expanded *", "17"]
    env = {"KEY": "set"}
    expected = (processes.folder + "\nset\nnot $expanded *\n").encode()
    if mode == "large":
        big = b"nontrivial\x00\xff" * 100_000
        result = processes.proc.run([processes.echo, words[1], "3"], cwd=processes.folder, env=env, stdin=big)
        assert result == Result(3, expected + big, b"diagnostic\n")
        return
    if mode == "stderr":
        stderr_log = processes.folder + "/stderr.log"
        result = processes.proc.run(words, cwd=processes.folder, env=env, stdin=b"", stdout_log=processes.log,
                                    stderr_log=stderr_log)
        assert result == Result(17)
        assert processes.read_file(stderr_log) == b"diagnostic\n"
        assert processes.read_log() == expected
        return
    if mode == "stdout":
        result = processes.proc.run(words, cwd=processes.folder, env=env, stdin=b"\0\xff", stdout_log=processes.log)
        assert result == Result(17, b"", b"diagnostic\n")
        assert processes.read_log() == expected + b"\0\xff"
        result = processes.proc.run(words, cwd=processes.folder, env=env, stdin=b"", stdout_log=processes.log)
        assert result == Result(17, b"", b"diagnostic\n")
        assert processes.read_log() == expected
        return
    result = processes.proc.run(words, cwd=processes.folder, env=env, stdin=b"\0\xff")
    assert result == Result(17, expected + b"\0\xff", b"diagnostic\n")
    assert env == {"KEY": "set"}
    assert processes.proc.run(words, cwd=processes.folder, env=env, capture="merged", new_session=True) == Result(
        17, expected + b"diagnostic\n")
    assert processes.proc.run(words, cwd=processes.folder, env=env, capture="stdout") == Result(17, expected)
    for capture in ("discard", "inherit", "stderr"):
        assert processes.proc.run(words, cwd=processes.folder, env=env, capture=capture) == Result(17)


@pytest.mark.parametrize("case", [pytest.param("full", id="both-pipes-full"),
                                  pytest.param("grandchild", id="grandchild-holds-pipe")])
def test_run_deadline(processes, case):
    if not processes.real:
        pytest.skip("deadline cases require real processes")
    pid_file = Path(processes.folder) / "grandchild.pid"
    if case == "full":
        argv = [sys.executable, "-c", "import os, time; os.write(1, b'x' * 1_200_000); time.sleep(30)"]
    else:
        argv = ["/bin/sh", "-c", '/bin/sleep 30 & echo $! > "$1"; wait', "sh", str(pid_file)]
    try:
        start = time.monotonic()
        with pytest.raises(ProcessError) as failure:
            processes.proc.run(argv, timeout=2, stdin=b"input-pattern" * 100_000)
        elapsed = time.monotonic() - start
        assert failure.value.timeout == 2
        if case == "grandchild":
            pid = int(pid_file.read_text())
            until = time.monotonic() + 2
            while processes.proc.pid_alive(pid) and time.monotonic() < until:
                time.sleep(.02)
            assert not processes.proc.pid_alive(pid), f"grandchild {pid} survived timeout"
        assert elapsed < 10, f"run took {elapsed:.2f}s for a 2s timeout"
    finally:
        if pid_file.exists():
            try:
                os.kill(int(pid_file.read_text()), signal.SIGKILL)
            except ProcessLookupError:
                pass


@pytest.mark.parametrize("method", ["descendants", "ancestors", "ppid"])
def test_ps_deadline(processes, monkeypatch, method):
    if not processes.real:
        pytest.skip("deadline cases require real processes")
    import dan.adapters.proc as proc_adapter

    pid_file = Path(processes.folder) / "ps-grandchild.pid"
    bin_dir = Path(processes.folder) / "bin"
    bin_dir.mkdir()
    ps = bin_dir / "ps"
    ps.write_text(f'#!/bin/sh\n/bin/sleep 8 & echo $! > "{pid_file}"; wait\n')
    ps.chmod(0o755)
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")
    monkeypatch.setattr(proc_adapter, "_PS_TIMEOUT_S", 1.0, raising=False)
    try:
        start = time.monotonic()
        if method == "ppid":
            assert processes.proc.ppid(os.getpid()) is None
        else:
            with pytest.raises(ProcessError) as failure:
                getattr(processes.proc, method)(1 if method == "descendants" else os.getpid())
            assert failure.value.timeout == 1.0
        elapsed = time.monotonic() - start
        assert elapsed < 4.5, f"{method} took {elapsed:.2f}s for a 1s timeout"
        pid = int(pid_file.read_text())
        until = time.monotonic() + 2
        while processes.proc.pid_alive(pid) and time.monotonic() < until:
            time.sleep(.02)
        assert not processes.proc.pid_alive(pid), f"grandchild {pid} survived timeout"
    finally:
        if pid_file.exists():
            try:
                os.kill(int(pid_file.read_text()), signal.SIGKILL)
            except ProcessLookupError:
                pass


def test_run_deadline_exited_race(processes, monkeypatch):
    if not processes.real:
        pytest.skip("deadline cases require real processes")
    if not hasattr(os, "waitid"):
        pytest.skip("the exited race needs os.waitid")
    killpg = os.killpg

    def exited(pid, sig):
        killpg(pid, sig)
        os.waitid(os.P_PID, pid, os.WEXITED | os.WNOWAIT)
        raise PermissionError(errno.EPERM, "operation not permitted")

    monkeypatch.setattr(os, "killpg", exited)
    start = time.monotonic()
    with pytest.raises(ProcessError) as failure:
        processes.proc.run([processes.sleep, "1"], timeout=.1)
    elapsed = time.monotonic() - start
    assert elapsed < 5
    assert failure.value.timeout == .1


def test_run_deadline_live_eperm(processes, monkeypatch):
    if not processes.real:
        pytest.skip("deadline cases require real processes")
    pids = []

    def denied(pid, sig):
        pids.append(pid)
        processes.children.append(pid)
        raise PermissionError(errno.EPERM, "operation not permitted")

    monkeypatch.setattr(os, "killpg", denied)
    start = time.monotonic()
    with pytest.raises(ProcessError) as failure:
        processes.proc.run([processes.sleep, "30"], timeout=.2)
    elapsed = time.monotonic() - start
    assert elapsed < 10
    assert failure.value.timeout == .2
    assert len(pids) == 1
    assert not processes.proc.pid_alive(pids[0])


def test_run_deadline_survivor(processes, monkeypatch):
    if not processes.real:
        pytest.skip("deadline cases require real processes")

    def denied(pid, sig):
        processes.children.append(pid)
        raise PermissionError(errno.EPERM, "operation not permitted")

    def refused(self):
        raise PermissionError(errno.EPERM, "operation not permitted")

    monkeypatch.setattr(os, "killpg", denied)
    monkeypatch.setattr(subprocess.Popen, "kill", refused)
    start = time.monotonic()
    with pytest.raises(ProcessError) as failure:
        processes.proc.run([processes.sleep, "30"], timeout=.2)
    elapsed = time.monotonic() - start
    assert elapsed < 10
    assert failure.value.timeout == .2
    assert "survived SIGKILL" in str(failure.value)
    assert len(processes.children) == 1
    assert getattr(failure.value, "pid", None) == processes.children[0]


def test_failures(processes):
    for run in (processes.proc.run, processes.proc.spawn_detached):
        with pytest.raises(ProcessError):
            run([processes.folder + "/absent"])
    with pytest.raises(ProcessError) as failure:
        processes.proc.run([processes.sleep, "5"], timeout=.03)
    assert failure.value.timeout == .03


def test_detached(processes):
    words = [processes.echo, "one", "0"]
    args = {"cwd": processes.folder, "env": {"KEY": "two"}, "log": processes.log}
    assert processes.proc.run(words, **args) == Result(0)
    pid = processes.proc.spawn_detached(words, **args)
    processes.children.append(pid)
    processes.await_exit(pid)
    assert processes.read_log() == (processes.folder + "\ntwo\none\ndiagnostic\n").encode() * 2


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


def test_descendants(processes):
    parent, child = processes.family()
    assert processes.proc.pid_alive(child)
    assert child in processes.proc.descendants(parent)
    processes.proc.kill_tree(parent, signal.SIGTERM)
    processes.await_exit(child)
    processes.await_exit(parent)


def test_ancestors(processes):
    parent, child = processes.family()
    result = processes.proc.ancestors(child)
    assert len(result) > 1 and result == [parent, *processes.proc.ancestors(parent)]
    for pid in (2**31 - 1, 1):
        assert processes.proc.ancestors(pid) == []
    for bad in (0, -1, "1", 1.0):
        with pytest.raises(ProcessError):
            processes.proc.ancestors(bad)


def test_ppid(processes):
    parent, child = processes.family()
    assert processes.proc.ppid(child) == parent
    assert processes.proc.ppid(2**31 - 1) is None
    processes.proc.kill_tree(parent, signal.SIGTERM)
    processes.await_exit(child)
    processes.await_exit(parent)
    assert processes.proc.ppid(child) is None
    for bad in (0, -1, "1", 1.0):
        with pytest.raises(ProcessError):
            processes.proc.ppid(bad)
    if processes.real:
        assert processes.proc.ppid(os.getpid()) == os.getppid()


def test_ppid_zombie(processes):
    if not processes.real:
        pytest.skip("zombie process is adapter-only")
    if sys.platform != "darwin":
        pytest.skip("pid_alive's zombie check is macOS-only (sysctl)")
    child = subprocess.Popen(["/bin/sleep", "0"])
    try:
        os.waitid(os.P_PID, child.pid, os.WEXITED | os.WNOWAIT)
        state = subprocess.run(["ps", "-o", "stat=", "-p", str(child.pid)], capture_output=True, text=True)
        assert state.stdout.strip().startswith("Z")
        assert processes.proc.ppid(child.pid) is None
    finally:
        child.wait()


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


@pytest.mark.parametrize("processes,mode", [
    pytest.param("adapter", "normal", id="adapter-normal"),
    pytest.param("adapter", "exception", id="adapter-exception"),
    pytest.param("fake", "normal", id="fake-normal"),
    pytest.param("fake", "exception", id="fake-exception"),
], indirect=["processes"])
def test_held_signals(processes, mode):
    signals = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT, signal.SIGUSR1)
    original = signal.pthread_sigmask(signal.SIG_UNBLOCK, signals) if processes.real else None
    try:
        previous = set(processes.blocked())
        with processes.proc.held_signals((signal.SIGUSR1,)):
            outer = previous | {signal.SIGUSR1}
            assert set(processes.blocked()) == outer
            with pytest.raises(RuntimeError) if mode == "exception" else nullcontext():
                with processes.proc.held_signals((signal.SIGTERM, signal.SIGHUP)):
                    held = outer | {signal.SIGTERM, signal.SIGHUP}
                    assert set(processes.blocked()) == held
                    with processes.proc.held_signals((signal.SIGINT,)):
                        assert set(processes.blocked()) == held | {signal.SIGINT}
                    assert set(processes.blocked()) == held
                    if mode == "exception":
                        raise RuntimeError("inside scope")
            assert set(processes.blocked()) == outer
        assert set(processes.blocked()) == previous
    finally:
        if processes.real:
            signal.pthread_sigmask(signal.SIG_SETMASK, original)


@pytest.mark.parametrize("signum", [signal.SIGTERM, signal.SIGHUP, signal.SIGINT], ids=["term", "hup", "int"])
def test_term_scope(processes, signum):
    signals = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)
    previous = {sig: processes.handler(sig) for sig in signals}
    with pytest.raises(KeyboardInterrupt) as error:
        with processes.proc.interrupt_on_term():
            assert processes.handler(signum) != previous[signum]
            processes.terminate(signum)
    assert error.value.signum == signum
    assert {sig: processes.handler(sig) for sig in signals} == previous


def test_term_scope_install_failure(processes, monkeypatch):
    if not processes.real:
        pytest.skip("signal installation is adapter-only")
    signals = (signal.SIGTERM, signal.SIGHUP, signal.SIGINT)
    previous = {sig: signal.getsignal(sig) for sig in signals}
    install = signal.signal
    installed = set()

    def fail_second(signum, handler):
        if installed and signum not in installed:
            raise OSError("install failed")
        installed.add(signum)
        return install(signum, handler)

    try:
        with monkeypatch.context() as patch:
            patch.setattr(signal, "signal", fail_second)
            with pytest.raises(OSError, match="install failed"):
                with processes.proc.interrupt_on_term():
                    pass
        assert {sig: signal.getsignal(sig) for sig in signals} == previous
    finally:
        for sig, handler in previous.items():
            install(sig, handler)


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


def test_pump_forwards_streams(processes, capfdbinary):
    proc = processes.proc
    pid = proc.start_job([processes.echo, "hello", "9"], cwd=processes.folder, env={"KEY": "x"}, watch=True)
    processes.children.append(pid)
    try:
        more = True
        while more:
            more, _ = proc.pump(pid, .1)
    finally:
        proc.close_output(pid)
    assert processes.written(capfdbinary) == {
        1: (processes.folder + "\nx\nhello\n").encode(),
        2: b"diagnostic\n",
    }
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
