# codechi:test rit
"""Restart intent is atomic and idempotent and does not enqueue mail."""
from types import SimpleNamespace

import pytest

from dan.cli.cmd_restart_when_safe import cmd_restart_when_safe
from dan.fakes.clock import FakeClock
from dan.team.team import Team
from dan.testing.commands import commands
from dan.testing.scheduler import FakeStore
from dan.testing.team import team_inputs


@pytest.mark.parametrize("names, marked, unknown", [
    pytest.param(["core"], {"core"}, None, id="key"),
    pytest.param(["Coordinator-core"], {"core"}, None, id="display"),
    pytest.param(["demo-core"], {"core"}, None, id="agent"),
    pytest.param(["Designer-Demo"], {"Designer-Demo"}, None, id="explicit-designer"),
    pytest.param(["all"], {"orc", "core"}, None, id="all-skips-designer"),
    pytest.param(["all", "Designer-Demo"], {"orc", "core", "Designer-Demo"}, None, id="all-and-designer"),
    pytest.param(["core", "missing-session"], set(), "missing-session", id="unknown-atomic"),
])
def test_restart_when_safe(tmp_path, capsys, names, marked, unknown):
    team = Team(*team_inputs(tmp_path, product="demo", lanes=["core"],
                             assistants={"Designer-Demo": {"role": "designer"}},
                             env={"HOME": str(tmp_path)}))
    messages = []
    store = FakeStore()
    store.add("general", "Orc", "NOTE", "Coord-core", "core", "existing")
    rt = SimpleNamespace(log=messages.append, store=store)
    args = SimpleNamespace(targets=names)
    clock = FakeClock(1_800_000_000)
    ports = commands(clock=clock)
    if unknown:
        with pytest.raises(SystemExit, match=unknown):
            cmd_restart_when_safe(ports, team, rt, args)
        assert messages == []
    else:
        cmd_restart_when_safe(ports, team, rt, args)
        output = capsys.readouterr().out
        first = team.load_state()
        assert {key: first[key].get("restart_marked_at") for key in marked} == dict.fromkeys(marked, 1_800_000_000)
        clock.sleep(60)
        cmd_restart_when_safe(ports, team, rt, args)
        assert capsys.readouterr().out == output
        assert team.load_state() == first
        assert any("Designer-Demo" in line and "skipped" in line for line in messages) == (names == ["all"])
    assert {key for key, record in team.load_state().items() if record.get("restart_pending")} == marked
    assert store.latest_id() == 1
