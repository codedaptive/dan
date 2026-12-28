# codechi:test zit
import os
import signal

import pytest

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
