# codechi:test rit
"""Halt cleans only the halted team's disposable zone folders."""

from copy import deepcopy
from dataclasses import replace
from types import SimpleNamespace

import pytest

from dan.cli.cmd_halt import cmd_halt
from dan.fakes.terminals import FakeTerminals
from dan.model.errors import TerminalError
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
        pytest.param("zone-clean-env", False, id="zone-clean-env"),
    ],
)
def test_cmd_halt(halt_teams, capsys, tmp_path, case, enabled):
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
    elif case == "zone-clean-env":
        assert [("MAKEFILES" in env, "CODETEAM_HOME" in env) for env in setup.make_envs] == [(False, False)] * 2
        assert [env["HOME"] for env in setup.make_envs] == [str(tmp_path)] * 2
    else:
        assert [setup.teams[1].ports.files.read_bytes(zone / output / "artifact") for zone in zones[1]
                for output in ("cargo-target", "target", ".build")] == [b"build output\n"] * 6


@pytest.mark.parametrize(
    "case",
    [
        pytest.param("interrupt", id="hc-interrupt-then-stop"),
        pytest.param("finished", id="hc-wait-ends-when-not-live"),
        pytest.param("live", id="hc-still-live-killed"),
        pytest.param("killed-then-loop-tick", id="hc-killed-then-loop-tick"),
        pytest.param("idle", id="hc-idle-no-interrupt"),
        pytest.param("no-address", id="hc-no-recorded-address"),
        pytest.param("kill-error", id="hc-kill-refused"),
        pytest.param("kill-late", id="hc-kill-finishes-after-poll"),
        pytest.param("herdr", id="herdr-seat-unchanged"),
    ],
)
def test_cmd_halt_seat_transport(exit_dialog_setup, halt_teams, capsys, monkeypatch, case):
    if case in ("live", "killed-then-loop-tick"):
        setup = halt_teams("halted-build-output", False)
        team = setup.teams[0]
        assert setup.commands.files.exists(setup.zones[0][0] / "target")
    else:
        setup = exit_dialog_setup
        team = setup.team
    seat, clock = team.sessions()[0], Clock()
    setup.rt.herdr.status[seat.agent] = "working"
    sent, sent_times, kill_times = [], [], []

    def record(address, text):
        sent.append((address, text))
        sent_times.append((text, clock.now()))
        if case == "finished" and text == "\x1b":
            terminals.exit(address, 0)

    terminals = FakeTerminals(on_input=record)
    rt = Runtime(team, replace(setup.rt.ports, clock=clock, open_terminals=lambda _: terminals), log=setup.rt.log)
    if case not in ("herdr", "no-address"):
        address = put_seat(rt, seat, "staff")
        terminals.report(address, "idle" if case == "idle" else "working")
    elif case == "no-address":
        address = terminals.run("unrelated", str(seat.cwd), ["bash"],
                                labels={"dan.team": team.product, "dan.seat": seat.agent}).address
    if case == "killed-then-loop-tick":
        kill, tick_snapshots = terminals.kill, []
        def snapshot_before_kill(address, machine=None):
            tick_base = team.load_state()
            tick_snapshots.append((tick_base, deepcopy(tick_base)))
            return kill(address, machine)
        monkeypatch.setattr(terminals, "kill", snapshot_before_kill)
    elif case == "kill-error":
        attempts = []
        def refuse(address, machine=None):
            attempts.append(address)
            raise TerminalError("refused", address)
        monkeypatch.setattr(terminals, "kill", refuse)
    elif case == "interrupt":
        kill = terminals.kill
        def timed_kill(address, machine=None):
            kill_times.append(clock.now())
            return kill(address, machine)
        monkeypatch.setattr(terminals, "kill", timed_kill)
    elif case == "kill-late":
        kill, sleep, pending = terminals.kill, clock.sleep, []
        def delayed_kill(address, machine=None):
            pending.append((address, machine))
            return terminals.get(address, machine)
        def finish_on_sleep(seconds):
            sleep(seconds)
            if pending:
                kill(*pending.pop(0))
        monkeypatch.setattr(terminals, "kill", delayed_kill)
        monkeypatch.setattr(clock, "sleep", finish_on_sleep)
    ports = (replace(setup.commands, clock=clock) if case in ("live", "killed-then-loop-tick")
             else commands(clock=clock, zone_folders=lambda *_: []))
    exit_code = None
    try:
        wait, grace = (40, 20) if case == "interrupt" else (15, 0)
        cmd_halt(ports, team, rt, SimpleNamespace(reason="test", wait=wait, grace=grace))
    except SystemExit as error:
        exit_code = error.code

    if case == "killed-then-loop-tick":
        tick_base, tick_st = tick_snapshots[0]
        tick_st[seat.key]["stopping_at"] = None
        team.save_state(tick_st, tick_base)

    output = capsys.readouterr().out
    if case in ("interrupt", "live", "idle", "kill-late", "killed-then-loop-tick"):
        assert exit_code is None
        assert any(seat.display in line and "killed" in line for line in output.splitlines())
        assert team.load_state()[seat.key]["stop_reason"] == "killed"
        assert terminals.get(address).state == "finished"
        assert terminals.get(address).reason == "killed"
    elif case == "kill-error":
        assert exit_code == 1
        assert attempts == [address]
        assert any(seat.display in line and "not ended" in line for line in output.splitlines())
        assert terminals.get(address).state == "live"
    else:
        assert exit_code is None
        assert "every session has exited" in output
    if case == "interrupt":
        assert sent[0] == (address, "/exit\r")
        assert any(sent[i:i + 2] == [(address, "\x1b"), (address, "/exit\r")]
                   for i in range(1, len(sent) - 1))
        assert len(kill_times) == 1
        first_exit = next(t for text, t in sent_times if text == "/exit\r")
        assert next(t for text, t in sent_times if text == "\x1b") - first_exit >= 20
        assert kill_times[0] - first_exit >= 40
    elif case == "finished":
        assert (address, "\x1b") in sent
    elif case == "live":
        assert not setup.commands.files.exists(setup.zones[0][0] / "target")
    elif case == "idle":
        assert (address, "/exit\r") in sent
        assert (address, "\x1b") not in sent
    elif case == "no-address":
        assert sent == []
        assert terminals.get(address).state == "live"
    elif case == "herdr":
        assert sent == []
    if case in ("interrupt", "finished"):
        assert (seat.agent, "esc") not in rt.herdr.keys
        assert (seat.agent, "/exit") not in rt.herdr.prompts
    if case == "herdr":
        assert not [key for key in rt.herdr.keys if key[0] == seat.agent]
