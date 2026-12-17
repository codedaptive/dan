# codechi:test rit
"""The two argument forms record a wait or display pending messages."""
from types import SimpleNamespace

import pytest

from dan.cli.cmd_await import cmd_await
from dan.testing.commands import commands
from dan.testing.scheduler import FakeStore
from dan.testing.scheduler_team import FakeTeam


def test_record_wait(tmp_path):
    team = FakeTeam(str(tmp_path), ["a"])
    ports = commands(channels=lambda team: team.t)
    cmd_await(ports, team, None, SimpleNamespace(name="a", feature="feat-b"))
    ports.record_wait.assert_called_once_with(team.t, SimpleNamespace(lane="a", feature="feat-b"))


@pytest.mark.parametrize("waiting", [False, True])
def test_await_one_name(tmp_path, waiting, capsys):
    team = FakeTeam(str(tmp_path), ["a"])
    store = FakeStore()
    if waiting:
        mid = store.add("general", "Orc", "NOTE", "Coord-a", "a", "private")
    args = SimpleNamespace(name="a", feature=None, now=True, timeout=None)
    cmd_await(commands(), team, SimpleNamespace(store=store), args)
    out = capsys.readouterr().out
    assert (f"#{mid} NOTE from Orc" if waiting else "nothing waiting for Coord-a") in out
    assert "private" not in out
