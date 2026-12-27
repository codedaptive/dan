# codechi:test rit
"""Halt answers Claude Code's exit dialog for a seat at a live recorded address; down sends /exit to that address."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from dan.cli.cmd_down import cmd_down
from dan.cli.cmd_halt import cmd_halt
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
from dan.scheduler.runtime import Runtime
from dan.testing.commands import commands
from dan.testing.scheduler_put_seat import put_seat

from loop_support import SCREEN_EMPTY, Clock, ExitDialogPane, FakeHerdr


@pytest.mark.parametrize("read_error, expected", [
    pytest.param(False, ["1", "\r"], id="dialog"),
    pytest.param(True, ["\x1b", "/exit\r"], id="read-error"),
])
def test_cmd_halt_answers_exit_dialog(halt_teams, read_error, expected):
    setup = halt_teams("source-and-ledger", False)
    team, rt = setup.teams[0], setup.rt
    session = team.sessions()[0]
    rt.herdr = FakeHerdr({session.agent: "working"})
    rt.herdr.births[session.agent] = 1001.0
    team.save_state({session.key: {"starting_at": 1000.0}})
    address = put_seat(rt, session, "staff")
    rt.terminals.report(address, "working" if read_error else "idle")
    rt.terminals.write(address, SCREEN_EMPTY)
    sent, output = [], []
    read = rt.terminals.read

    def on_input(target, text):
        sent.append((target, text))
        if text == "/exit\r":
            rt.terminals.set_screen(target, ExitDialogPane(1, "unchanged").screen())
        elif text == "\r":
            rt.terminals.exit(target, 0)

    def read_screen(target, lines=0, machine=None):
        if read_error and sent:
            raise TerminalError("finished", "gone")
        return read(target, lines, machine)

    rt.terminals.set_input(on_input)
    rt.terminals.read = read_screen
    ports = replace(setup.commands, clock=Clock(), out=output.append)
    args = SimpleNamespace(reason="test", wait=6, grace=0 if read_error else 100)
    cmd_halt(ports, team, rt, args)
    if not read_error:
        assert f"{session.display}: background work stopped, exiting" in output
    else:
        assert f"{team.product}: killed after 6 s: {session.display}" in output
    assert sent == [(address, "/exit\r")] + [(address, key) for key in expected]
    assert rt.herdr.keys == rt.herdr.prompts == []


@pytest.mark.parametrize("workspace, closed", [(False, []), (True, ["w1"])])
def test_cmd_down_close_at_recorded_address(exit_dialog_setup, workspace, closed):
    setup = exit_dialog_setup
    setup.herdr.screen = SCREEN_EMPTY
    setup.herdr.births["extract"] = 1001.0
    if not workspace:
        setup.herdr.workspaces = lambda: []
    setup.team.save_state({"extract": {"starting_at": 1000.0}})
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    rt = Runtime(setup.team, replace(setup.rt.ports, open_terminals=lambda _: terminals), log=setup.logs.append)
    terminals.report(put_seat(rt, setup.session, "extract"), "idle")
    cmd_down(commands(), setup.team, rt, SimpleNamespace(close=True))
    assert setup.herdr.workspace_closes == closed
    assert sent == [("t1", "/exit\r")]
    assert setup.herdr.prompts == []
