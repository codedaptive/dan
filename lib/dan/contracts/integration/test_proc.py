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
