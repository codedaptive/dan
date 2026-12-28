# codechi:test zit
from dataclasses import replace
from types import SimpleNamespace

import pytest
from dan.cli.cmd_down import cmd_down
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
from dan.scheduler.runtime import Runtime
from dan.testing.commands import commands
from dan.testing.scheduler_put_seat import put_seat

from loop_support import Clock, SCREEN_EMPTY


@pytest.mark.parametrize("case, remaining", [
    pytest.param("finished", [], id="finished-seat-and-loop"),
    pytest.param("exit-on-stop", [], id="finished-after-stop"),
    pytest.param("live-loop", ["loop"], id="live-loop"),
    pytest.param("live-seat", ["extract"], id="live-seat-named-once"),
    pytest.param("no-close", [], id="without-close-then-close"),
    pytest.param("rm-error", ["spare"], id="remove-error-continues"),
])
def test_cmd_down_close(exit_dialog_setup, monkeypatch, case, remaining):
    setup = exit_dialog_setup
    clock, output = Clock(), []
    terminals = FakeTerminals()
    rt = Runtime(setup.team, replace(setup.rt.ports, clock=clock, open_terminals=lambda _: terminals),
                 log=setup.logs.append)
    setup.team.save_state({"extract": {"starting_at": 1000.0}})
    seat = put_seat(rt, setup.session, "extract")
    terminals.report(seat, "idle")
    terminals.write(seat, SCREEN_EMPTY)
    if case not in ("exit-on-stop", "live-seat"):
        terminals.exit(seat, 0)
    if case == "exit-on-stop":
        terminals.set_input(lambda address, text: terminals.exit(address, 0) if text == "/exit\r" else None)

    spare = terminals.run("spare", "/", ["spare"], labels={"dan.team": "fake", "dan.seat": "spare"})
    terminals.exit(spare.address, 0)
    loop = terminals.run("loop", "/", ["loop"], labels={"dan.team": "fake", "dan.seat": "loop"})
    if case != "live-loop":
        terminals.exit(loop.address, 0)
    other_finished = terminals.run("other-finished", "/", ["other"], labels={"dan.team": "other"})
    terminals.exit(other_finished.address, 0)
    terminals.run("other-live", "/", ["other"], labels={"dan.team": "other"})
    other_before = terminals.list({"dan.team": "other"}, finished=True)
    if case == "rm-error":
        remove = terminals.rm

        def fail_spare(address, machine=None):
            if terminals.get(address, machine).name == "spare":
                raise TerminalError("refused", "cannot remove spare")
            return remove(address, machine)

        monkeypatch.setattr(terminals, "rm", fail_spare)

    ports = commands(clock=clock, out=output.append)
    if case == "no-close":
        cmd_down(ports, setup.team, rt, SimpleNamespace(close=False))
        assert sorted(t.name for t in terminals.list({"dan.team": "fake"}, finished=True)) == [
            "extract", "loop", "spare"]
    cmd_down(ports, setup.team, rt, SimpleNamespace(close=True))

    assert terminals.list({"dan.team": "other"}, finished=True) == other_before
    if case == "live-loop":
        assert [line for line in output if line.startswith("loop:")] == ["loop: still running, not removed"]
    if case == "live-seat":
        assert [line for line in output if line.startswith("Coord-extract:")] == [
            "Coord-extract: still running after 180 s"]
    if case == "rm-error":
        lines = [line for line in output if line.startswith("spare:")]
        assert len(lines) == 1
        assert lines[0].startswith("spare: not removed:")
        assert "cannot remove spare" in lines[0]
    assert sorted(t.name for t in terminals.list({"dan.team": "fake"}, finished=True)) == remaining
