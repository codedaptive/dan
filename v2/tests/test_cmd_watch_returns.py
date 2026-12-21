# codechi:test zut
from types import SimpleNamespace

import pytest

from dan.cli.cmd_watch import cmd_watch
from dan.fakes.mailstore import FakeMailStore
from dan.testing import scheduler as loop
from dan.testing.commands import commands
from dan.testing.scheduler_team import FakeTeam


@pytest.mark.parametrize("waiting_now,command_count", [(True, 3), (False, 1)],
                         ids=["waiting-now", "arrives-later"])
def test_watch_returns(tmp_path, capsys, waiting_now, command_count):
    team = FakeTeam(str(tmp_path), ["a"])
    store = FakeMailStore(loop.clock)
    if waiting_now:
        store.add("general", "Orc", "NOTE", "Coord-a", "a", "hello")
        for _ in range(command_count):
            store.add("general", "codeteam", "RUNTIME", "Coord-a", "a", "/compact")
    else:
        loop.clock.call_later(
            30, lambda: store.add("general", "codeteam", "RUNTIME", "Coord-a", "a", "/compact")
        )
    start = loop.clock.elapsed_ns
    cmd_watch(commands(), team, SimpleNamespace(store=store), SimpleNamespace(name="a", now=False, timeout=None))
    elapsed = loop.clock.elapsed_ns - start
    output = capsys.readouterr().out
    if waiting_now:
        assert "1 message(s) waiting for Coord-a" in output
    assert f"{command_count} loop command(s) waiting for Coord-a" in output
    assert "end your turn" in output
    if waiting_now:
        assert elapsed == 0
    else:
        assert elapsed < 60 * 1_000_000_000
