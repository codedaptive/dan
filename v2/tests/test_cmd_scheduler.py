# codechi:test rit
"""Command and loop interleavings on the same team's state."""
from dataclasses import replace

from dan.fakes.terminals import FakeTerminals
from dan.scheduler.record_start import record_start
from dan.scheduler.runtime import Runtime
from dan.testing.commands import commands
from dan.cli.cmd_halt import cmd_halt
from dan.cli.cmd_launch import cmd_launch
from dan.cli.cmd_status import cmd_status
from dan.cli.cmd_drop import cmd_drop
from dan.cli.cmd_down import cmd_down
from dan.cli.cmd_sleep import cmd_sleep
from dan.cli.cmd_up import cmd_up
import unittest
from types import SimpleNamespace

import pytest
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import DiskTeam, ExitDialogPane, KilledStartSetup, make_runtime
from dan.testing.scheduler_panes import FakeHerdr

class CommandStartTests(KilledStartSetup, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.args = SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=False, no_loop=True)

    def test_killed_start_up_persists_first_staff(self):
        from unittest import mock

        from dan.testing.stagger import Clock

        def run(address, argv, env):
            if terminals.get(address).name == "b":
                raise KeyboardInterrupt()

        clock = Clock()
        terminals = FakeTerminals(on_start=run)
        self.rt = Runtime(self.team, replace(self.rt.ports, open_terminals=lambda _: terminals), self.logs.append,
                          hc_core=self.rt.hc_core)
        with mock.patch("dan.testing.scheduler.clock.now", clock.now), mock.patch("dan.testing.scheduler.clock.sleep", clock.sleep):
            with self.assertRaises(KeyboardInterrupt):
                cmd_up(commands(), self.team, self.rt, self.args)
        record = self.team.load_state().get("a", {})
        self.assertTrue(record.get("starting_at"))
        self.assertEqual(record.get("sid"), "sid-1")

    def test_killed_start_later_up_refuses_recent_start(self):
        self.team.save_state({"a": {"starting_at": loop.clock.now() - 10, "sid": "sid-existing"}})
        self.args.targets = ["a"]
        cmd_up(commands(), self.team, self.rt, self.args)
        self.assertEqual(self.rt.terminals.list(), [])
        self.assertTrue(any("Coord-a: started" in line and "not started again" in line for line in self.logs))

    def test_tick_preserves_interleaved_cli_drop(self):
        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "task")
        self.store.mark(mid, "delivered")
        self.team.save_state({"a": {"status": "idle", "awaiting_turn": True, "last_mids": [mid],
                                    "last_mid": mid, "delivered_at": loop.clock.now()}})
        self.rt.terminals.report(put_seat(self.rt, self.team.session("a"), "a"), "idle")
        self.rt.backup = lambda st, now: cmd_drop(commands(),
            self.team, self.rt, SimpleNamespace(ids=[str(mid)], note=None))
        self.rt.tick()
        record = self.team.load_state()["a"]
        self.assertEqual(self.store.get(mid)["state"], "dropped")
        self.assertEqual(record["last_mids"], [])
        self.assertIs(record["awaiting_turn"], False)

    def test_sleep_preserves_interleaved_tick_fields(self):
        self.team.save_state({"a": {"status": "idle", "awaiting_turn": True, "delivered_seq": 1}})
        self.rt.terminals.report(put_seat(self.rt, self.team.session("a"), "a"), "idle")
        listed = self.rt.terminals.list

        def list_with_tick(labels):
            obs = listed(labels)
            self.team.update_state("a", {"awaiting_turn": False, "delivered_seq": 7})
            return obs

        self.rt.terminals.list = list_with_tick
        cmd_sleep(commands(), self.team, self.rt, SimpleNamespace(name="Coord-a", force=False))
        record = self.team.load_state()["a"]
        self.assertEqual(record["stop_reason"], "sleep")
        self.assertIs(record["exit_confirmed"], False)
        self.assertTrue(record["stopping_at"])
        self.assertIs(record["awaiting_turn"], False)
        self.assertEqual(record["delivered_seq"], 7)

    def test_killed_start_gap_launch_keeps_concurrent_other_record(self):
        self.team.session("a").kind = "lane"
        listed = self.rt.terminals.list
        newer = {"sid": "other-process", "starting_at": loop.clock.now()}

        def list_with_start(labels):
            obs = listed(labels)
            self.team.save_state({"b": newer.copy()})
            return obs

        self.rt.terminals.list = list_with_start
        cmd_launch(commands(), self.team, self.rt, SimpleNamespace(targets=["a"], now=False, resume=False))
        disk = self.team.load_state()
        self.assertEqual(disk.get("b", {}).get("sid"), "other-process")
        self.assertTrue(disk.get("a", {}).get("wake_requested"))
        self.assertEqual(listed(), [])

@pytest.mark.parametrize("status, age, dialog, prompts, first_key, included, excluded, reason, bg", [
    pytest.param("working", 60, False, [], None, "restarted", "/exit sent", None, False,
                 id="recent-restart-forced"),
    pytest.param("working", 400, False, [("t1", "/exit\r")], None, "/exit sent", None, "asked", False,
                 id="restart-window-passed-forced"),
    pytest.param("idle", None, True, [], "1", "ends with its background work", "left running", "asked", False,
                 id="forced-dialog-exit-and-stop"),
])
def test_real_cmd_sleep(exit_dialog_setup, capsys, status, age, dialog, prompts, first_key, included, excluded,
                        reason, bg):
    setup = exit_dialog_setup
    now = loop.clock.now()
    rec = {"state_since": now - 120} if dialog else {"starting_at": now - age}
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    rt = Runtime(setup.team, replace(setup.rt.ports, open_terminals=lambda _: terminals), log=setup.logs.append)
    setup.team._write_state({"extract": rec})
    address = put_seat(rt, setup.session, "extract")
    terminals.report(address, status)
    if dialog:
        pane = ExitDialogPane(1, "close")
        terminals.write(address, pane.screen())

        def on_input(target, text):
            sent.append((target, text))
            terminals._screens[target] = pane.press(text)

        terminals._input = on_input
    cmd_sleep(commands(), setup.team, rt, SimpleNamespace(name="Coord-extract", force=True))
    out = capsys.readouterr().out
    saved = setup.team.load_state()["extract"]
    assert sent == ([(address, first_key)] if first_key else prompts)
    assert setup.herdr.prompts == []
    assert setup.herdr.keys == []
    assert included in out
    if excluded:
        assert excluded not in out
    if reason:
        assert saved["stop_reason"] == reason
    if bg:
        assert saved["bg_until"] > now
    else:
        assert not saved.get("bg_until")

@pytest.mark.parametrize("loop_listed", [True, False], ids=["loop-alive", "loop-absent"])
@pytest.mark.parametrize("listed, recorded, expected", [
    pytest.param(True, True, "working", id="listed-recorded"),
    pytest.param(False, True, "absent", id="unlisted-recorded"),
    pytest.param(True, False, "absent", id="listed-unrecorded"),
])
def test_cmd_status_terminal_listing(exit_dialog_setup, capsys, listed, recorded, expected, loop_listed):
    setup = exit_dialog_setup
    terminals = setup.rt.ports.open_terminals({})
    loop.files.write_text(setup.team.dir / "heartbeat", str(int(loop.clock.now())))
    if loop_listed:
        terminals.run("loop", str(setup.team.data.root), ["loop"],
                      labels={"dan.team": setup.team.product, "dan.seat": "loop"})
    seat = setup.session
    term = terminals.run(seat.agent, str(seat.cwd), ["bash"],
                         labels={"dan.team": setup.team.product, "dan.seat": seat.agent})
    terminals.report(term.address, "working")
    rec = {}
    if recorded:
        record_start(rec, term.address, loop.clock.now() - 400, "mail", None)
    setup.team._write_state({seat.key: rec})
    if not listed:
        terminals.exit(term.address, 0)
    cmd_status(commands(), setup.team, setup.rt, SimpleNamespace())
    output = capsys.readouterr().out
    assert ("loop alive" if loop_listed else "loop NOT RUNNING") in output
    line = next(line for line in output.splitlines() if seat.display in line)
    assert line.split()[1] == expected

def test_cmd_sleep_terminal_listing(exit_dialog_setup):
    setup = exit_dialog_setup
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    rt = Runtime(setup.team, replace(setup.rt.ports, open_terminals=lambda _: terminals), log=setup.logs.append)
    seat = setup.session
    term = terminals.run(seat.agent, str(seat.cwd), ["bash"],
                         labels={"dan.team": setup.team.product, "dan.seat": seat.agent})
    terminals.report(term.address, "idle")
    rec = {"starting_at": loop.clock.now() - 400}
    record_start(rec, term.address, loop.clock.now() - 400, "mail", None)
    setup.team._write_state({seat.key: rec})
    cmd_sleep(commands(), setup.team, rt, SimpleNamespace(name=seat.display, force=False))
    assert sent == [(term.address, "/exit\r")]

@pytest.mark.parametrize("live", [pytest.param(True, id="listed"), pytest.param(False, id="absent")])
def test_cmd_launch_terminal_listing(exit_dialog_setup, capsys, live):
    setup = exit_dialog_setup
    terminals = setup.rt.ports.open_terminals({})
    seat = setup.session
    seat.kind = "staff"
    setup.herdr.status[seat.agent] = "absent"
    term = terminals.run(seat.agent, str(seat.cwd), ["bash"],
                         labels={"dan.team": setup.team.product, "dan.seat": seat.agent})
    terminals.report(term.address, "idle")
    rec = {}
    record_start(rec, term.address, loop.clock.now() - 400, "mail", None)
    setup.team._write_state({seat.key: rec})
    if not live:
        terminals.exit(term.address, 0)
    cmd_launch(commands(), setup.team, setup.rt, SimpleNamespace(targets=[seat.key], now=True, resume=False))
    if live:
        assert "already running" in capsys.readouterr().out
        assert [t.address for t in terminals.list()] == [term.address]
    else:
        assert len(terminals.list()) == 1
        assert setup.team.load_state()[seat.key]["reason"] == "up"

@pytest.mark.parametrize("mode", ["no-loop", "start-loop", "alive-loop"])
@pytest.mark.parametrize("live", [pytest.param(True, id="listed"), pytest.param(False, id="absent")])
def test_cmd_up_terminal_listing(exit_dialog_setup, capsys, live, mode):
    setup = exit_dialog_setup
    setup.team.product = "demo"
    observed = []
    terminals = FakeTerminals(on_start=lambda address, argv, env: observed.append(set(rt.hc_core.running)))
    rt = make_runtime(setup.team, herdr=setup.herdr, store=setup.store, terminals=terminals, log=setup.logs.append)
    markers = []
    setup.team.render_roles = lambda: (observed.append(set(rt.hc_core.running)), markers.append(
        (loop.files.exists(setup.team.dir / "up"), loop.files.exists(setup.team.dir / "down"))))
    loop.files.write_text(setup.team.dir / "down", "down")
    labels = {"dan.team": "demo", "dan.seat": "loop"}
    old_loop = None
    if mode == "alive-loop":
        old_loop = terminals.run("old-loop", str(setup.team.data.root), ["loop"], labels=labels)
        loop.files.write_text(setup.team.dir / "heartbeat", str(int(loop.clock.now())))
    seat = setup.session
    seat.kind = "staff"
    setup.herdr.status[seat.agent] = "absent"
    term = terminals.run(seat.agent, str(seat.cwd), ["bash"],
                         labels={"dan.team": setup.team.product, "dan.seat": seat.agent})
    terminals.report(term.address, "idle")
    rec = {}
    record_start(rec, term.address, loop.clock.now() - 400, "mail", None)
    setup.team._write_state({seat.key: rec})
    if not live:
        terminals.exit(term.address, 0)
    observed.clear()
    cmd_up(commands(), setup.team, rt,
           SimpleNamespace(if_was_up=False, loop_only=False, targets=[seat.key], resume=False, no_loop=mode == "no-loop"))
    assert markers == [(True, False)]
    assert observed and all(core == {"dan-demo"} for core in observed)
    loops = terminals.list(labels)
    assert len(loops) == (0 if mode == "no-loop" else 1)
    if old_loop:
        assert loops[0].address == old_loop.address
    if live:
        assert "already running" in capsys.readouterr().out
        assert terminals.get(term.address).state == "live"
    else:
        assert len(terminals.list({"dan.team": "demo", "dan.seat": seat.agent})) == 1
        assert setup.team.load_state()[seat.key]["reason"] == "up"

def test_cmd_down_terminal_listing(tmp_path):
    team = DiskTeam(tmp_path, ["a", "b"])
    sent = []
    terminals = FakeTerminals(on_input=lambda address, text: sent.append((address, text)))
    base = make_runtime(team, herdr=FakeHerdr({"a": "idle", "b": "idle"}), log=lambda _: None)
    rt = Runtime(team, replace(base.ports, open_terminals=lambda _: terminals), log=lambda _: None)
    st, addresses = {}, []
    for seat in team.sessions():
        term = terminals.run(seat.agent, str(seat.cwd), ["bash"],
                             labels={"dan.team": team.product, "dan.seat": seat.agent})
        terminals.report(term.address, "idle")
        st[seat.key] = {}
        record_start(st[seat.key], term.address, loop.clock.now() - 400, "mail", None)
        addresses.append(term.address)
    team._write_state(st)
    cmd_down(commands(), team, rt, SimpleNamespace(close=False))
    assert sent == [(address, "/exit\r") for address in addresses]
    assert all(terminals.get(address).state == "live" for address in addresses)
    saved = team.load_state()
    for seat in team.sessions():
        assert saved[seat.key]["stopping_at"]
        assert saved[seat.key]["stop_reason"] == "asked"

def test_cmd_halt_terminal_listing(exit_dialog_setup, capsys):
    setup = exit_dialog_setup
    terminals = setup.rt.ports.open_terminals({})
    seat = setup.session
    term = terminals.run(seat.agent, str(seat.cwd), ["bash"],
                         labels={"dan.team": setup.team.product, "dan.seat": seat.agent})
    rec = {}
    record_start(rec, term.address, loop.clock.now() - 400, "mail", None)
    setup.team._write_state({seat.key: rec})
    terminals.exit(term.address, 0)
    try:
        cmd_halt(commands(zone_folders=lambda *_: []), setup.team, setup.rt,
                 SimpleNamespace(reason="test", wait=0, grace=60))
    except SystemExit:
        pytest.fail("halt waited for a seat absent from the terminal list")
    assert "every session has exited" in capsys.readouterr().out
