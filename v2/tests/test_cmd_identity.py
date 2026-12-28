# codechi:test rit
"""Halt answers Claude Code's exit dialog for a seat at a live recorded address; down sends /exit to that address."""
from dataclasses import replace
from types import SimpleNamespace

import pytest
from dan.cli.cmd_down import cmd_down
from dan.cli.cmd_halt import cmd_halt
from dan.cli.cmd_sleep import cmd_sleep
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


@pytest.fixture(params=[
    pytest.param("own", id="own"),
    pytest.param("other-seat", id="other-seat"),
    pytest.param("other-team", id="other-team"),
    pytest.param("gone", id="gone"),
])
def identity_case(request, halt_teams):
    setup = halt_teams("source-and-ledger", False)
    team = setup.teams[0]
    first, second = team.sessions()[:2]
    sent, output, logs = [], [], []
    clock = Clock()
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    rt = Runtime(team, replace(setup.rt.ports, clock=clock, open_terminals=lambda _: terminals), log=logs.append)
    rt.herdr = FakeHerdr({first.agent: "working", second.agent: "working"})
    address = put_seat(rt, first, "first")
    other = put_seat(rt, second, "second")
    for target in (address, other):
        terminals.report(target, "idle")
        terminals.write(target, SCREEN_EMPTY)
    case = request.param
    if case in ("other-seat", "other-team"):
        labels = {"dan.seat": "someone-else"} if case == "other-seat" else {"dan.team": "other-team"}
        terminals.label(address, labels)
        terminals.set_screen(address, ExitDialogPane(1, "unchanged").screen())
    if case == "gone":
        address = "t99"
        state = team.load_state()
        state[first.key]["address"] = address
        team.save_state(state)
    ports = replace(setup.commands, clock=clock, out=output.append)
    return SimpleNamespace(case=case, team=team, first=first, second=second, address=address, other=other,
                           rt=rt, terminals=terminals, ports=ports, sent=sent, output=output, logs=logs)


def test_stop_terminal_identity(identity_case):
    c = identity_case
    stopped = c.rt.stop(c.first, c.team.load_state())
    assert stopped is (c.case == "own")
    assert [text for address, text in c.sent if address == c.address] == (["/exit\r"] if c.case == "own" else [])
    if c.case != "own":
        assert any(c.first.display in line and "unknown owner" in line for line in c.logs)


def test_cmd_down_terminal_identity(identity_case):
    c = identity_case
    cmd_down(c.ports, c.team, c.rt, SimpleNamespace(close=False))
    assert [text for address, text in c.sent if address == c.other] == ["/exit\r"]
    assert [text for address, text in c.sent if address == c.address] == (["/exit\r"] if c.case == "own" else [])
    assert any(c.first.display in line and "unknown owner" in line for line in c.output) is (c.case != "own")


def test_cmd_sleep_terminal_identity(identity_case):
    c = identity_case
    cmd_sleep(c.ports, c.team, c.rt, SimpleNamespace(name=c.first.key, force=False))
    assert [text for address, text in c.sent if address == c.address] == (["/exit\r"] if c.case == "own" else [])
    if c.case != "own":
        assert any(c.first.display in line and "unknown owner" in line for line in c.output)
        assert not any(c.first.display in line and "not running" in line for line in c.output)


def test_cmd_halt_terminal_identity(identity_case, monkeypatch):
    c = identity_case
    c.terminals.report(c.other, "working")
    before = c.terminals.get(c.address) if c.case != "gone" else None
    killed, interrupted = [], []
    kill, interrupt = c.terminals.kill, c.terminals.interrupt

    def record_kill(address, machine=None):
        killed.append(address)
        return kill(address, machine)

    def record_interrupt(address, machine=None):
        interrupted.append(address)
        return interrupt(address, machine)

    monkeypatch.setattr(c.terminals, "kill", record_kill)
    monkeypatch.setattr(c.terminals, "interrupt", record_interrupt)
    exit_code = None
    try:
        cmd_halt(c.ports, c.team, c.rt, SimpleNamespace(reason="test", wait=6, grace=0))
    except SystemExit as error:
        exit_code = error.code
    assert exit_code == (None if c.case == "own" else 1)
    assert (c.other, "/exit\r") in c.sent
    assert c.other in killed
    assert c.terminals.get(c.other).state == "finished"
    assert c.terminals.get(c.other).reason == "killed"
    assert c.team.load_state()[c.second.key]["stop_reason"] == "killed"
    if c.case == "own":
        assert (c.address, "/exit\r") in c.sent
        assert c.address in killed
        assert any("every session has exited" in line for line in c.output)
    else:
        assert not any(address == c.address for address, _ in c.sent)
        assert c.address not in interrupted and c.address not in killed
        if before is not None:
            assert c.terminals.get(c.address) == before
        assert any(c.first.display in line and "unknown owner" in line for line in c.output)
