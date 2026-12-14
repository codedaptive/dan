"""Command and loop interleavings on the same team's state."""
import time
import unittest
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from codeteam2 import cli
from dan.testing import scheduler as loop

from conftest import NOW, ExitDialogPane, KilledStartSetup, owned


class CommandStartTests(KilledStartSetup, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.cmd_up = cli.cmd_up
        self.args = SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=False, no_loop=True)
        self.enterContext(patch.object(time, "time", loop.clock.now))

    def test_killed_start_up_persists_first_staff(self):
        from functools import partial
        from unittest import mock

        from dan.team.up_start import up_start
        from dan.testing.stagger import Clock

        def run(pane, command):
            if pane == "p-b":
                raise KeyboardInterrupt()
            self.herdr.runs.append((pane, command))

        clock = Clock()
        self.herdr.pane_run = run
        with mock.patch("dan.testing.scheduler.clock.now", clock.now), mock.patch("codeteam2.cli.cmd_up.up_start", partial(up_start, clock)):
            with self.assertRaises(KeyboardInterrupt):
                self.cmd_up(self.team, self.rt, self.args)
        record = self.team.load_state().get("a", {})
        self.assertTrue(record.get("starting_at"))
        self.assertEqual(record.get("sid"), "sid-1")

    def test_killed_start_later_up_refuses_recent_start(self):
        self.team.save_state({"a": {"starting_at": loop.clock.now() - 10, "sid": "sid-existing"}})
        self.args.targets = ["a"]
        self.cmd_up(self.team, self.rt, self.args)
        self.assertEqual(self.herdr.runs, [])
        self.assertTrue(any("Coord-a: started" in line and "not started again" in line for line in self.logs))

    def test_tick_preserves_interleaved_cli_drop(self):
        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "task")
        self.store.mark(mid, "delivered")
        self.herdr.status["a"] = "idle"
        self.team.save_state({"a": {"status": "idle", "awaiting_turn": True, "last_mids": [mid],
                                    "last_mid": mid, "delivered_at": loop.clock.now()}})
        self.rt.backup = lambda st, now: cli.cmd_drop(
            self.team, self.rt, SimpleNamespace(ids=[str(mid)], note=None))
        self.rt.tick()
        record = self.team.load_state()["a"]
        self.assertEqual(self.store.get(mid)["state"], "dropped")
        self.assertEqual(record["last_mids"], [])
        self.assertIs(record["awaiting_turn"], False)

    def test_sleep_preserves_interleaved_tick_fields(self):
        self.herdr.status["a"] = "idle"
        self.herdr.births["a"] = 1000.0
        st = {"a": {"status": "idle", "awaiting_turn": True, "delivered_seq": 1}}
        owned(self.herdr, st, "a")          # the process in its pane is the one its start recorded
        self.team.save_state(st)
        observe = self.rt.observe

        def observe_with_tick(ws):
            obs = observe(ws)
            self.team.update_state("a", {"awaiting_turn": False, "delivered_seq": 7})
            return obs

        self.rt.observe = observe_with_tick
        cli.cmd_sleep(self.team, self.rt, SimpleNamespace(name="Coord-a", force=False))
        record = self.team.load_state()["a"]
        self.assertEqual(record["stop_reason"], "sleep")
        self.assertIs(record["exit_confirmed"], False)
        self.assertTrue(record["stopping_at"])
        self.assertIs(record["awaiting_turn"], False)
        self.assertEqual(record["delivered_seq"], 7)

    def test_killed_start_gap_launch_keeps_concurrent_other_record(self):
        from codeteam2.cli import cmd_launch
        self.team.session("a").kind = "lane"
        observe = self.rt.observe
        newer = {"sid": "other-process", "starting_at": loop.clock.now()}

        def observe_with_start(ws):
            obs = observe(ws)
            self.team.save_state({"b": newer.copy()})
            return obs

        self.rt.observe = observe_with_start
        cmd_launch(self.team, self.rt, SimpleNamespace(targets=["a"], now=False, resume=False))
        disk = self.team.load_state()
        self.assertEqual(disk.get("b", {}).get("sid"), "other-process")
        self.assertTrue(disk.get("a", {}).get("wake_requested"))
        self.assertEqual(self.herdr.runs, [])


@pytest.mark.parametrize("status, age, dialog, prompts, first_key, included, excluded, reason, bg", [
    pytest.param("working", 60, False, [], None, "restarted", "/exit sent", None, False,
                 id="recent-restart-forced"),
    pytest.param("working", 400, False, [("extract", "/exit")], None, "/exit sent", None, "asked", False,
                 id="restart-window-passed-forced"),
    pytest.param("idle", None, True, [], "1", "ends with its background work", "left running", "asked", False,
                 id="forced-dialog-exit-and-stop"),
])
def test_real_cmd_sleep(exit_dialog_setup, capsys, monkeypatch, status, age, dialog, prompts, first_key, included, excluded,
                        reason, bg):
    setup = exit_dialog_setup
    monkeypatch.setattr(time, "time", loop.clock.now)
    now = loop.clock.now()
    rec = {"state_since": now - 120} if dialog else {"starting_at": now - age}
    setup.herdr.births["extract"] = now - 400
    owned(setup.herdr, {"extract": rec}, "extract")         # its pane holds the process its start recorded
    setup.team._write_state({"extract": rec})
    setup.herdr.status["extract"] = status
    if dialog:
        setup.herdr.pane = ExitDialogPane(1, "close")
        setup.herdr.screen = setup.herdr.pane.screen()
    cli.cmd_sleep(setup.team, setup.rt, SimpleNamespace(name="Coord-extract", force=True))
    out = capsys.readouterr().out
    saved = setup.team.load_state()["extract"]
    assert setup.herdr.prompts == prompts
    assert setup.herdr.keys == ([("extract", first_key)] if first_key else [])
    assert included in out
    if excluded:
        assert excluded not in out
    if reason:
        assert saved["stop_reason"] == reason
    if bg:
        assert saved["bg_until"] > now
    else:
        assert not saved.get("bg_until")



def test_real_cmd_down(exit_dialog_setup, monkeypatch):
    """down's forced /exit is recorded in the team's state on disk."""
    setup = exit_dialog_setup
    st = {"extract": {"state_since": NOW - 120}}
    setup.herdr.births["extract"] = NOW - 120
    owned(setup.herdr, st, "extract")                       # its pane holds the process its start recorded
    setup.team._write_state(st)
    setup.herdr.screen = "❯ "
    monkeypatch.setattr(time, "sleep", lambda _: None)
    monkeypatch.setattr(loop.clock, "now", lambda: NOW)
    cli.cmd_down(setup.team, setup.rt, SimpleNamespace(close=False))
    saved = setup.team.load_state()["extract"]
    assert setup.herdr.prompts == [("extract", "/exit")]
    assert (saved.get("stop_reason"), saved.get("stopping_at")) == ("asked", NOW)
