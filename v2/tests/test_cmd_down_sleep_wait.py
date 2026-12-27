# codechi:test zit
from copy import copy
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from dan.cli.cmd_down import cmd_down
from dan.cli.cmd_sleep import cmd_sleep
from dan.fakes.clock import FakeClock
from dan.fakes.terminals import FakeTerminals
from dan.testing.commands import commands
from dan.testing.scheduler_put_seat import put_seat
from loop_support import make_runtime


@pytest.fixture
def stop_case(exit_dialog_setup):
    setup = exit_dialog_setup
    clock = FakeClock(1000)
    sent = []
    finish = [False]

    def on_input(address, text):
        sent.append((address, text, clock.now()))
        if finish[0] and text == "/exit\r":
            clock.call_later(1, lambda: terminals.exit(address, 0))

    terminals = FakeTerminals(on_input=on_input)
    terminals.events = Mock(wraps=terminals.events)
    rt = make_runtime(setup.team, herdr=setup.herdr, store=setup.store, terminals=terminals, clock=clock,
                      log=setup.logs.append)
    setup.team._write_state({setup.session.key: {"starting_at": 600}})
    address = put_seat(rt, setup.session, setup.session.key)
    terminals.report(address, "idle")
    return SimpleNamespace(team=setup.team, seat=setup.session, rt=rt, clock=clock, sent=sent,
                           finish=finish, terminals=terminals, address=address)


@pytest.mark.parametrize("case", ["exits", "stays-live", "halted"])
def test_cmd_down_waits(stop_case, case):
    s = stop_case
    s.finish[0] = case == "exits"
    if case == "halted":
        s.team.ports.files.write_text(s.team.home / "HALTED", "halted")
    if case == "stays-live":
        other = copy(s.seat)
        other.key, other.agent, other.display = "other", "other", "Coord-other"
        s.team.sessions().append(other)
        address = put_seat(s.rt, other, other.key)
        s.terminals.report(address, "idle")
    output = []
    start = s.clock.now()
    cmd_down(commands(clock=s.clock, out=output.append), s.team, s.rt, SimpleNamespace(close=False))
    assert s.sent[0][:2] == (s.address, "/exit\r")
    assert len(s.sent) == (2 if case == "stays-live" else 1)
    elapsed = s.clock.now() - s.sent[0][2]
    if case == "exits":
        assert s.terminals.get(s.address).state != "live"
        assert 0 < elapsed < 180
        assert not any("still running" in line for line in output)
    elif case == "stays-live":
        assert 180 <= elapsed < 184
        assert s.sent[1][:2] == (address, "/exit\r")
        for name in ("Coord-extract", "Coord-other"):
            assert any(name in line and "still running after 180 s" in line for line in output)
    else:
        assert s.clock.now() - start == 2.5
        assert not any("still running" in line for line in output)
    s.terminals.events.assert_not_called()


@pytest.mark.parametrize("case", ["exits", "stays-live"])
def test_cmd_sleep_waits(stop_case, case):
    s = stop_case
    s.finish[0] = case == "exits"
    output = []
    cmd_sleep(commands(clock=s.clock, out=output.append), s.team, s.rt,
              SimpleNamespace(name="Coord-extract", force=True))
    assert len(s.sent) == 1 and s.sent[0][:2] == (s.address, "/exit\r")
    if case == "exits":
        assert s.terminals.get(s.address).state != "live"
        assert "Coord-extract: ended" in output
    else:
        assert s.clock.now() - s.sent[0][2] >= 180
        assert any("Coord-extract" in line and "still running after 180 s" in line for line in output)
    s.terminals.events.assert_not_called()
