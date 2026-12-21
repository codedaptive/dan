# codechi:test zit
"""Session transactions and terminal pacing with in-memory time, processes and files."""

from pathlib import Path
from types import SimpleNamespace

import pytest
from dan.fakes.clock import FakeClock
from dan.fakes.files import FakeFiles
from dan.fakes.proc import FakeProc
from dan.fakes.session import FakeCommand
from dan.model.process import Result
from dan.runtime.session import Session


@pytest.fixture
def ports():
    clock = FakeClock(1000)
    proc = FakeProc(clock)
    return SimpleNamespace(
        clock=clock,
        files=FakeFiles("/team", clock=clock),
        proc=proc,
        run=FakeCommand(proc),
        env={},
        checkout=Path("/tool"),
        plugin_writer=None, open_team=None, open_panes=None,
    )


def test_registry_rollback(ports):
    session = Session(ports)
    team = SimpleNamespace(home=Path("/team"))
    with session.registry_txn(team) as registry:
        registry["lane"] = {"pid": 17}
    with pytest.raises(RuntimeError):
        with session.registry_txn(team) as registry:
            registry["lane"]["pid"] = 13
            raise RuntimeError("abort")
    with session.registry_txn(team) as registry:
        assert registry == {"lane": {"pid": 17}}
    assert not ports.files.exists("/team/registry.tmp")


def test_two_sessions_share_launch_stamp(ports):
    stamp = Path("/team/terminal/stamp")
    Session(ports).reserve_terminal_launch_slot(stamp)
    ports.clock.sleep(4)
    Session(ports).reserve_terminal_launch_slot(stamp)
    assert ports.clock.monotonic() == 10
    assert float(ports.files.read_text(stamp)) == 1010


def test_tmux_uses_configured_socket(ports):
    session = Session(ports)
    session.TMUX, session.TMUX_SOCKET = "/bin/tmux", "demo"

    def tmux(call):
        return 0, Result(0, (" ".join(call.argv[1:]) + "\n").encode())

    ports.proc.programs[session.TMUX] = tmux
    assert session.tmux("list-sessions").stdout == "-L demo list-sessions\n"
