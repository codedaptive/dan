"""Process promises shared by the local and simulated program runners."""
import signal

import pytest

from dan.model.errors import ProcessError
from dan.model.process import Result

pytest_plugins = ["dan.contracts.program.proc"]


def test_run(processes):
    words = [processes.echo, "not $expanded *", "17"]
    env = {"KEY": "set"}
    expected = (processes.folder + "\nset\nnot $expanded *\n").encode()
    result = processes.proc.run(words, cwd=processes.folder, env=env, stdin=b"\0\xff")
    assert result == Result(17, expected + b"\0\xff", b"diagnostic\n")
    assert env == {"KEY": "set"}
    assert processes.proc.run(words, cwd=processes.folder, env=env, capture="merged", new_session=True) == Result(
        17, expected + b"diagnostic\n")
    assert processes.proc.run(words, cwd=processes.folder, env=env, capture="stdout") == Result(17, expected)
    for capture in ("discard", "inherit"):
        assert processes.proc.run(words, cwd=processes.folder, env=env, capture=capture) == Result(17)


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
        birth = processes.proc.birth(pid)
        if birth is not None:
            assert len(birth.split(".")[1]) == 6
            assert not processes.proc.pid_alive(pid, started=float(birth) - 1)
        processes.proc.signal(pid, signal.SIGTERM, group=group)
        processes.await_exit(pid)
        assert not processes.proc.pid_alive(pid)
    for bad in (0, -1):
        assert not processes.proc.pid_alive(bad)
        assert processes.proc.birth(bad) is None
        with pytest.raises(ProcessError):
            processes.proc.signal(bad, signal.SIGTERM)
        with pytest.raises(ProcessError):
            processes.proc.kill_tree(bad, signal.SIGTERM)


def test_descendants(processes):
    parent, child = processes.family()
    assert processes.proc.pid_alive(child)
    processes.proc.kill_tree(parent, signal.SIGTERM)
    processes.await_exit(child)
    processes.await_exit(parent)
