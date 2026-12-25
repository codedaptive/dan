# codechi:test rit
"""Halt cleans only the halted team's disposable zone folders."""

from dataclasses import replace
from types import SimpleNamespace

import pytest

from dan.cli.cmd_halt import cmd_halt
from dan.fakes.terminals import FakeTerminals
from dan.scheduler.runtime import Runtime
from dan.testing.commands import commands
from dan.testing.scheduler_put_seat import put_seat

from loop_support import Clock




@pytest.mark.parametrize(
    ("case", "enabled"),
    [
        pytest.param("halted-build-output", False, id="disabled-build-output"),
        pytest.param("source-and-ledger", False, id="source-and-ledger"),
        pytest.param("other-team", False, id="other-team"),
        pytest.param("halted-build-output", True, id="enabled-build-output"),
        pytest.param("someone-inside", False, id="someone-inside"),
        pytest.param("not-own-work-tree", False, id="not-own-work-tree"),
    ],
)
def test_cmd_halt(halt_teams, capsys, case, enabled):
    setup = halt_teams(case, enabled)
    roots, zones = setup.roots, setup.zones
    files = setup.commands.files
    cmd_halt(setup.commands, setup.teams[0], setup.rt, SimpleNamespace(reason="test halt", wait=0, grace=0))

    if case == "halted-build-output":
        assert [str(zone / output) for zone in zones[0] for output in ("cargo-target", "target", ".build")
                if files.exists(zone / output)] == []
    elif case == "source-and-ledger":
        assert [files.read_bytes(zone / "source.txt") for zone in zones[0]] == [b"tracked source\n"] * 2
        assert [files.read_bytes(roots[0] / "workcrews" / lane / "ledger" / "orders" / "order.txt")
                for lane in ("alpha", "beta")] == [b"ledger contents\n"] * 2
    elif case in ("someone-inside", "not-own-work-tree"):
        kept = {"workcrews/alpha/fixture-exchange-alpha/" + output + "/artifact"
                for output in ("cargo-target", "target", ".build")}
        if case == "not-own-work-tree":
            kept |= {"workcrews/alpha/" + output + "/artifact" for output in ("cargo-target", "target", ".build")}
        assert {path.relative_to(roots[0]).as_posix() for path in files.walk_files(roots[0]) if path.name == "artifact"} == kept
        if case == "someone-inside":
            assert [line for line in capsys.readouterr().out.splitlines()
                    if "left build output" in line and str(zones[0][0]) in line] != []
    else:
        assert [setup.teams[1].ports.files.read_bytes(zone / output / "artifact") for zone in zones[1]
                for output in ("cargo-target", "target", ".build")] == [b"build output\n"] * 6


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("interrupt", id="hc-interrupt-then-stop"),
        pytest.param("finished", id="hc-wait-ends-when-not-live"),
        pytest.param("live", id="hc-still-live-exits-1"),
        pytest.param("herdr", id="herdr-seat-unchanged"),
    ],
)
def test_cmd_halt_seat_transport(exit_dialog_setup, halt_teams, capsys, case):
    if case == "live":
        setup = halt_teams("halted-build-output", False)
        team = setup.teams[0]
        assert setup.commands.files.exists(setup.zones[0][0] / "target")
    else:
        setup = exit_dialog_setup
        team = setup.team
    seat, clock = team.sessions()[0], Clock()
    setup.rt.herdr.status[seat.agent] = "working"
    sent = []

    def record(address, text):
        sent.append((address, text))
        if case == "finished" and text == "\x1b":
            terminals.exit(address, 0)

    terminals = FakeTerminals(on_input=record)
    rt = Runtime(team, replace(setup.rt.ports, clock=clock, open_terminals=lambda _: terminals), log=setup.rt.log)
    if case != "herdr":
        address = put_seat(rt, seat, "staff")
        terminals.report(address, "working")
    ports = (replace(setup.commands, clock=clock) if case == "live"
             else commands(clock=clock, zone_folders=lambda *_: []))
    exit_code = None
    try:
        cmd_halt(ports, team, rt, SimpleNamespace(reason="test", wait=15, grace=0))
    except SystemExit as error:
        exit_code = error.code

    output = capsys.readouterr().out
    if case in ("interrupt", "live"):
        assert exit_code == 1
        assert "still running after 15 s" in output
        assert f"{seat.display} (working)" in output
    else:
        assert exit_code is None
        assert "every session has exited" in output
    if case == "interrupt":
        assert sent[0] == (address, "/exit\r")
        assert any(sent[i:i + 2] == [(address, "\x1b"), (address, "/exit\r")]
                   for i in range(1, len(sent) - 1))
    elif case == "finished":
        assert (address, "\x1b") in sent
    elif case == "live":
        assert not setup.commands.files.exists(setup.zones[0][0] / "target")
    elif case == "herdr":
        assert sent == []
    if case in ("interrupt", "finished"):
        assert (seat.agent, "esc") not in rt.herdr.keys
        assert (seat.agent, "/exit") not in rt.herdr.prompts
    if case == "herdr":
        assert not [key for key in rt.herdr.keys if key[0] == seat.agent]
