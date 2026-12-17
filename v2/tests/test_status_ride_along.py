# codechi:test rit
"""Ride-along mail does not make a session's CLI waiting count nonzero."""
import pytest
from types import SimpleNamespace
from dan.cli.cmd_status import cmd_status
from dan.cli.cmd_watch import cmd_watch
from dan.fakes.mailstore import FakeMailStore
from dan.testing import scheduler as loop
from dan.testing.commands import commands

from loop_support import FakeHerdr, FakeTeam, make_runtime


@pytest.mark.parametrize("command,real_mail,expected", [
    ("watch", False, "nothing waiting for Coord-a"),
    ("status", False, "0"),
    ("watch", True, "1 message(s) waiting for Coord-a"),
    ("status", True, "1"),
], ids=["watch-ride-only", "status-ride-only", "watch-with-mail", "status-with-mail"])
def test_ride_along_waiting(tmp_path, capsys, command, real_mail, expected):
    team = FakeTeam(tmp_path, ["a"])
    team.halted = lambda: False
    team.update_state("a", {"state_since": loop.clock.now()})
    store = FakeMailStore(loop.clock)
    rt = make_runtime(team, herdr=FakeHerdr({}), store=store)
    ride_id = store.add("general", "codeteam", "REQUEST", "Coord-a", "a", "PATROL", ride=True)
    if real_mail:
        store.add("general", "Orc", "NOTE", "Coord-a", "a", "hello")

    action = cmd_watch if command == "watch" else cmd_status
    action(commands(), team, rt, SimpleNamespace(name="a", now=True, timeout=None))
    output = capsys.readouterr().out
    if command == "watch":
        assert expected in output
        if real_mail:
            assert f"#{ride_id} rides along with the next message" in output
    else:
        row = next(line.split() for line in output.splitlines() if line.split()[:1] == ["Coord-a"])
        assert row[3] == expected
