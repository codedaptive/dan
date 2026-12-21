"""Run the command contract using the process contract's echo program."""

import ctypes
import errno
import os
import signal
import subprocess
import sys
from contextlib import ExitStack
from types import SimpleNamespace

import pytest

from dan.adapters import session
from dan.adapters.is_terminal import is_terminal
from dan.adapters.read_line import read_line
from dan.fakes.clock import FakeClock
from dan.fakes.proc import FakeProc
from dan.fakes.session import CommandFailed, FakeCommand, FakeOwnedSpawn
from dan.fakes.terminal import FakeTerminal
from dan.model.errors import ProcessError


@pytest.fixture(params=["adapter", "fake"])
def terminal_input(request):
    with ExitStack() as stack:
        def make(text, tty):
            if request.param == "fake":
                return FakeTerminal(text, tty)
            if tty:
                master, read_fd = os.openpty()
                stack.callback(os.close, master)
            else:
                read_fd, write_fd = os.pipe()
                os.write(write_fd, text.encode())
                os.close(write_fd)
            stream = stack.enter_context(os.fdopen(read_fd, "r", newline=""))
            return SimpleNamespace(
                is_terminal=lambda: is_terminal(stream),
                read_line=lambda: read_line(stream),
            )
        yield make


@pytest.fixture
def command(processes):
    return SimpleNamespace(
        run=subprocess.run if processes.real else FakeCommand(processes.proc),
        failure=subprocess.CalledProcessError if processes.real else CommandFailed,
        echo=processes.echo,
        folder=processes.folder,
    )


@pytest.fixture(params=["adapter", "fake"])
def owned(request, monkeypatch):
    """Exercise the adapter's actual argv encoding and handlers with in-memory OS calls."""
    proc = FakeProc(FakeClock(), env={"LANG": "en_US.UTF-8"})
    if request.param == "fake":
        return SimpleNamespace(proc=proc, spawn=FakeOwnedSpawn(proc, lambda: sys.stderr))

    handlers = {}
    case = SimpleNamespace(proc=proc, spawn=session.spawn_owned, early=None, forwarded=[], handlers=handlers)

    def spawn(pid, program, actions, attr, args, env):
        assert actions is None  # No redirection of the inherited standard streams.
        assert program == args[0] and args[-1] is None
        assert list(env) == [b"LANG=en_US.UTF-8", None]
        if case.early:
            handlers[case.early](case.early, None)
        try:
            pid._obj.value = proc.start_job([word.decode() for word in args[:-1]], stream=False)
        except ProcessError:
            return errno.ENOENT
        return 0

    libc = SimpleNamespace(
        posix_spawnattr_init=lambda attr: 0,
        responsibility_spawnattrs_setdisclaim=lambda attr, value: 0,
        posix_spawn=spawn,
    )
    monkeypatch.setattr(session, "ctypes", SimpleNamespace(
        util=SimpleNamespace(find_library=lambda name: name), CDLL=lambda name, use_errno: libc,
        c_void_p=ctypes.c_void_p, byref=ctypes.byref, c_char_p=ctypes.c_char_p, c_int=ctypes.c_int,
    ))
    monkeypatch.setattr(session, "signal", SimpleNamespace(
        SIGTERM=signal.SIGTERM, SIGINT=signal.SIGINT, SIGHUP=signal.SIGHUP, signal=handlers.__setitem__,
    ))
    monkeypatch.setattr(session, "os", SimpleNamespace(
        environ=proc.env, strerror=os.strerror, kill=lambda pid, sig: case.forwarded.append((pid, sig)),
    ))
    return case
