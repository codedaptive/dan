# codechi:test rit
"""Halt and down identify a terminal by its recorded address, not a herdr birth token."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from dan.cli.cmd_down import cmd_down
from dan.cli.cmd_halt import cmd_halt
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.runtime import Runtime
from dan.testing.commands import commands

from loop_support import SCREEN_EMPTY, Clock, FakeHerdr, put_seat


@pytest.mark.parametrize("case, key", [("nudge", "esc"), ("dialog", "enter")])
def test_cmd_halt_nudge_identity(halt_teams, case, key):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1001.0
    if case == "dialog":
        rt.herdr.reads = ["Exit and stop tasks"] * 3
    team.save_state({session.key: {"starting_at": 1000.0, "identity": {"pid": 4100, "birth": 1000.0}}})
    rt.terminals.report(put_seat(rt, session, "staff"), "working")
    with pytest.raises(SystemExit):
        cmd_halt(replace(setup.commands, clock=Clock()), team, rt, SimpleNamespace(reason="test", wait=6, grace=0))
    assert rt.herdr.keys[0] == (session.agent, key)
    assert rt.herdr.prompts == ([(session.agent, "/exit")] if case == "nudge" else [])
    assert not team.load_state()[session.key].get("unknown_owner")


@pytest.mark.parametrize("workspace, closed", [(False, []), (True, ["w1"])])
def test_cmd_down_close_identity(exit_dialog_setup, workspace, closed):
    setup = exit_dialog_setup
    setup.herdr.screen = SCREEN_EMPTY
    setup.herdr.births["extract"] = 1001.0
    if not workspace:
        setup.herdr.workspaces = lambda: []
    setup.team.save_state({"extract": {"starting_at": 1000.0, "identity": {"pid": 4100, "birth": 1000.0}}})
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    rt = Runtime(setup.team, replace(setup.rt.ports, open_terminals=lambda _: terminals), log=setup.logs.append)
    terminals.report(put_seat(rt, setup.session, "extract"), "idle")
    cmd_down(commands(), setup.team, rt, SimpleNamespace(close=True))
    assert setup.herdr.workspace_closes == closed
    assert sent == [("t1", "/exit\r")]
    assert setup.herdr.prompts == []
