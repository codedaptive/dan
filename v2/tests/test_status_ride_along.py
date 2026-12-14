"""Ride-along mail does not make a session's CLI waiting count nonzero."""
import pytest
from codeteam2 import cli
from dan.fakes.mailstore import FakeMailStore
from dan.testing import scheduler as loop
from dan.testing.commands import commands

from conftest import FakeHerdr, FakeTeam, make_runtime


@pytest.mark.parametrize("command,real_mail,expected", [
    ("watch", False, "nothing waiting for Coord-a"),
    ("status", False, "0"),
    ("watch", True, "1 message(s) waiting for Coord-a"),
    ("status", True, "1"),
], ids=["watch-ride-only", "status-ride-only", "watch-with-mail", "status-with-mail"])
def test_ride_along_waiting(tmp_path, monkeypatch, capsys, command, real_mail, expected):
    team = FakeTeam(tmp_path, ["a"])
    team.halted = lambda: False
    team.update_state("a", {"state_since": loop.clock.now()})
    store = FakeMailStore(loop.clock)
    monkeypatch.setattr(cli, "Team", lambda manifest: team)
    monkeypatch.setattr(cli, "command_ports", commands)
    monkeypatch.setattr(cli, "Runtime", lambda team, log: make_runtime(team, log=log, herdr=FakeHerdr({}), store=store))
    ride_id = store.add("general", "codeteam", "REQUEST", "Coord-a", "a", "PATROL", ride=True)
    if real_mail:
        store.add("general", "Orc", "NOTE", "Coord-a", "a", "hello")

    args = [command, team.manifest]
    if command == "watch":
        args.extend(["a", "--now"])
    cli.main(args)
    output = capsys.readouterr().out
    if command == "watch":
        assert expected in output
        if real_mail:
            assert f"#{ride_id} rides along with the next message" in output
    else:
        row = next(line.split() for line in output.splitlines() if line.split()[:1] == ["Coord-a"])
        assert row[3] == expected
