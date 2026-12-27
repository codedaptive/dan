# codechi:test zit
from types import SimpleNamespace

import pytest

from dan.cli.cmd_up import cmd_up
from dan.fakes.clock import FakeClock
from dan.fakes.hc_core import FakeHcCore
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
from dan.testing import scheduler as loop
from dan.testing.commands import commands
from dan.testing.scheduler_put_seat import put_seat

from loop_support import DiskTeam, FakeHerdr, make_runtime


@pytest.mark.parametrize("case,exit_code,end_reason", [
    pytest.param("core-stopped-then-up", None, "lost", id="core-stopped-then-up"),
    pytest.param("lost-event", None, "lost", id="lost-event"),
    pytest.param("finished", 0, None, id="finished"),
    pytest.param("start-finds-lost", None, "lost", id="start-finds-lost"),
])
def test_tick_seat_lost(case, exit_code, end_reason, monkeypatch):
    clock = FakeClock(2_000_000_000)
    monkeypatch.setattr(loop.clock, "now", clock.now)
    monkeypatch.setattr(loop.clock, "monotonic", clock.monotonic)
    team = DiskTeam(loop.root, ["a", "b"])
    team.halted = lambda: False
    team.render_roles = lambda: None
    team.approve_dirs = lambda warn=None: 0
    for seat in team.sessions():
        seat.kind = "staff"
    terminals = FakeTerminals()
    core = FakeHcCore({"dan-fake": terminals})
    core.ensure("dan-fake")
    logs = []
    rt = make_runtime(team, log=logs.append, herdr=FakeHerdr({"a": "idle", "b": "idle"}),
                      clock=clock, terminals=terminals, hc_core=core)
    addresses = {s.key: put_seat(rt, s, s.key) for s in team.sessions()}
    if case == "start-finds-lost":
        state = team.load_state()
        for key in "ab":
            state[key]["starting_at"] = clock.now()
        team.save_state(state)
        core.stop("dan-fake")
        core.ensure("dan-fake")
        for seat in team.sessions():
            assert rt.start(seat, team.load_state()) is False
            rec = team.load_state()[seat.key]
            assert rec["address"] == addresses[seat.key]
            assert rec["ended_at"] is not None
            assert rec["exit_code"] is None
            assert rec["end_reason"] == "lost"
            lines = [line for line in logs if line.startswith(f"run end {seat.display} at {addresses[seat.key]}")]
            assert len(lines) == 1
        return
    rt.tick()
    logs.clear()
    clock.sleep(60)
    if case == "core-stopped-then-up":
        core.stop("dan-fake")
        with pytest.raises(TerminalError) as error:
            rt.tick()
        assert error.value.kind == "core_unreachable"
        rt.run(once=True)
        assert any(line.startswith("tick error: TerminalError: core_unreachable") for line in logs)
        assert all(team.load_state()[key]["ended_at"] is None for key in "ab")
        core.ensure("dan-fake")
        affected = "ab"
    else:
        if case == "lost-event":
            terminals.lose(addresses["a"])
        else:
            terminals.exit(addresses["a"], 0)
        affected = "a"
    _, status = rt.tick()
    state = team.load_state()
    for key in affected:
        rec = state[key]
        assert rec["address"] == addresses[key]
        assert rec["ended_at"] is not None
        assert rec["exit_code"] == exit_code
        assert rec["end_reason"] == end_reason
        assert status[key] == "absent"
        lines = [line for line in logs if line.startswith(f"run end {team.session(key).display} at {addresses[key]}")]
        assert len(lines) == 1
        if exit_code is None:
            assert "exit code" not in lines[0]
    if case == "core-stopped-then-up":
        assert terminals.list() == []
        assert not any(line.startswith("start ") for line in logs)
        args = SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=True, no_loop=True)
        cmd_up(commands(clock=clock, out=lambda *args, **kwargs: None), team, rt, args)
        state = team.load_state()
        for key in "ab":
            assert state[key]["address"] != addresses[key]
            assert state[key]["previous_address"] == addresses[key]
            assert state[key]["reason"] == "up"
            assert state[key]["ended_at"] is None
            assert state[key]["end_reason"] is None
            assert terminals.get(state[key]["address"]).state == "live"
