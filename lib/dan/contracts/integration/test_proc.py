# codechi:test zit
import os
import signal
import sys
from pathlib import Path

import pytest

from dan.model.errors import ProcessError
from dan.model.process import Result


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
    for capture in ("discard", "inherit", "stderr"):
        assert processes.proc.run(words, cwd=processes.folder, env=env, capture=capture) == Result(17)


@pytest.mark.parametrize("case", ["tree", "escaped"])
def test_run_deadline_ends_tree(processes, case):
    if case == "escaped" and not processes.real:
        pytest.skip("FakeProc has no pipes")
    if processes.real and os.name != "nt":
        try:
            table = processes.proc.run(["ps", "-A", "-o", "pid=,ppid="])
        except ProcessError as error:
            pytest.skip(f"ps unavailable: {error}")
        if table.returncode:
            pytest.skip(f"ps unavailable: {table.stderr}")
    if not processes.real:
        child = processes.proc.spawn_detached([processes.sleep, "60"])
        processes.children.append(child)
        processes.proc.processes[child].parent = child + 1
        processes.proc.programs[sys.executable] = lambda call: (60, Result(0, f"{child}\n".encode()))
    if case == "escaped":
        middle = ("import subprocess, sys; from pathlib import Path; "
                  "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)']); "
                  "Path('middle-orphan').write_text(str(p.pid))")
        script = ("import subprocess, sys, time; from pathlib import Path; "
                  f"p = subprocess.Popen([sys.executable, '-c', {middle!r}]); "
                  "p.wait(); Path('orphan').write_text(Path('middle-orphan').read_text()); time.sleep(60)")
    else:
        script = ("import subprocess, sys, time; "
                  "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)']); "
                  "print(p.pid, flush=True); time.sleep(60)")
    with pytest.raises(ProcessError) as failure:
        processes.proc.run([sys.executable, "-c", script], cwd=processes.folder, timeout=5.0)
    grandchild = (int(Path(processes.folder, "orphan").read_text()) if case == "escaped"
                  else int(failure.value.output.strip()))
    if processes.real:
        processes.children.append(grandchild)
    assert failure.value.timeout == 5.0
    if case == "escaped":
        assert processes.proc.pid_alive(grandchild) is True
    else:
        processes.await_exit(grandchild)


def test_descendants(processes):
    parent, child = processes.family()
    assert processes.proc.pid_alive(child)
    assert child in processes.proc.descendants(parent)
    processes.proc.kill_tree(parent, signal.SIGTERM)
    processes.await_exit(child)
    processes.await_exit(parent)


@pytest.mark.parametrize("alive", [True, False])
def test_cwd(processes, alive):
    pid = processes.marked()
    if not alive:
        processes.proc.signal(pid, signal.SIGTERM)
        processes.await_exit(pid)
    cwd = processes.proc.cwd(pid)
    if alive:
        assert cwd is not None
        assert os.path.realpath(cwd) == os.path.realpath(processes.folder)
    else:
        assert cwd is None


@pytest.mark.parametrize("which,expected", [(0, [1]), (1, [2]), (2, [])])
def test_children(processes, which, expected):
    family = processes.family(grandchild=True)
    assert set(processes.proc.children(family[which])) == {family[index] for index in expected}


@pytest.mark.parametrize("alive", [True, False])
def test_find(processes, alive):
    pid = processes.marked()
    if not alive:
        processes.proc.signal(pid, signal.SIGTERM)
        processes.await_exit(pid)
    found = processes.proc.find(processes.folder)
    assert (pid in found) is alive
    assert os.getpid() not in found


@pytest.mark.parametrize("case", ["running", "exited", "zombie", "empty"])
def test_cwds(processes, case, skip_linux_zombie):
    if case == "zombie":
        skip_linux_zombie()
    if case == "empty" and processes.real:
        pytest.skip("a real process list always holds the test runner")
    other = processes.marked()
    pid = processes.family()[1] if case == "zombie" else processes.marked()
    if case != "running":
        processes.proc.signal(pid, signal.SIGTERM)
        processes.await_exit(pid)
    if case == "empty":
        processes.proc.signal(other, signal.SIGTERM)
        processes.await_exit(other)
        with pytest.raises(ProcessError):
            processes.proc.cwds()
        return
    cwds = processes.proc.cwds()
    assert all(isinstance(key, int) and (isinstance(value, str) or value is None)
               for key, value in cwds.items())
    assert cwds[other] == processes.folder
    if case == "running":
        assert cwds[pid] == processes.folder
    else:
        assert pid not in cwds


@pytest.mark.parametrize("case", ["detached", "own-group", "exited", "zombie", 0, -1])
def test_pgid(processes, case, skip_linux_zombie):
    if case == "zombie":
        skip_linux_zombie()
    if isinstance(case, int):
        pid, expected = case, None
    elif case == "own-group":
        pid = processes.proc.start_job(processes.hold, new_session=False)
        processes.children.append(pid)
        expected = processes.own_group
    elif case == "zombie":
        _, pid = processes.family()
        processes.proc.signal(pid, signal.SIGTERM)
        processes.await_exit(pid)
        expected = None
    else:
        pid = processes.marked()
        expected = pid
        if case == "exited":
            processes.proc.signal(pid, signal.SIGTERM)
            processes.await_exit(pid)
            expected = None
    if processes.real and os.name == "nt" and pid > 0:
        with pytest.raises(ProcessError):
            processes.proc.pgid(pid)
    else:
        assert processes.proc.pgid(pid) == expected


@pytest.mark.parametrize("case", ["running", "exited", 0, -1])
def test_parent(processes, case, skip_linux_zombie):
    if case == "exited":
        skip_linux_zombie()
    if isinstance(case, int):
        pid, expected = case, None
    else:
        expected, pid = processes.family()
        if case == "exited":
            processes.proc.signal(pid, signal.SIGTERM)
            processes.await_exit(pid)
            expected = None
    assert processes.proc.parent(pid) == expected
