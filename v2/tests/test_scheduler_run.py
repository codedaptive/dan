"""codeteam v2 unit tests: Runtime.run's pacing and the real tick against fakes."""
import unittest
from types import SimpleNamespace

from conftest import FakeHerdr, FakePath, FakeStore, FakeTeam  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402


class RunPacingTests(unittest.TestCase):
    def setUp(self):
        from unittest.mock import MagicMock
        self.team = SimpleNamespace(dir=MagicMock(), poll_s=30.0)
        self.herdr = SimpleNamespace(ensure_server=lambda _: None)
        self.logs = []
        self.rt = Runtime(self.team, log=self.logs.append, herdr=self.herdr, store=object())
        self.rt.manifest_mtime = lambda: None

    def run_for_sleeps(self, count):
        from unittest.mock import patch
        from codeteam2 import scheduler

        class StopRun(Exception):
            pass

        sleeps = []
        def sleep(seconds):
            sleeps.append(seconds)
            if len(sleeps) == count:
                raise StopRun()

        with (patch.object(scheduler.runtime_run, "open", create=True),
              patch.object(scheduler.runtime_run.fcntl, "flock"),
              patch.object(scheduler, "ts", return_value=1_000_000.0),
              patch.object(scheduler.runtime_run.time, "sleep", side_effect=sleep),
              self.assertRaises(StopRun)):
            self.rt.run()
        return sleeps

    def test_run_reobserves_three_due_deliveries_without_poll_delay(self):
        due = ["a", "b", "c"]
        delivered = []
        def tick():
            delivered.append(due.pop(0))
            self.rt.waited = len(due)
            return [], {}
        self.rt.tick = tick
        sleeps = self.run_for_sleeps(3)
        self.assertEqual(delivered, ["a", "b", "c"])
        self.assertEqual(sleeps, [1.0, 1.0, 30.0])
        self.assertLess(sum(sleeps), 90.0)

    def test_run_bounds_consecutive_quick_pauses_and_resets(self):
        def defer():
            self.rt.waited = 1
            return [], {}
        self.rt.tick = defer
        self.assertEqual(self.run_for_sleeps(12), [1.0] * 10 + [30.0, 1.0])

    def test_run_sleeps_full_poll_when_no_action_is_deferred(self):
        self.rt.tick = lambda: ([], {})
        self.assertEqual(self.run_for_sleeps(1), [30.0])

    def test_run_caps_quick_pause_at_poll_interval(self):
        self.team.poll_s = 0.5
        def defer():
            self.rt.waited = 1
            return [], {}
        self.rt.tick = defer
        self.assertEqual(self.run_for_sleeps(1), [0.5])
        self.team.poll_s = 30.0
        self.assertEqual(self.run_for_sleeps(1), [1.0])

    def test_run_sleeps_full_poll_after_error_before_action_loop(self):
        calls = []
        def defer_then_fail():
            calls.append(1)
            if len(calls) == 1:
                self.rt.waited = 1
                return [], {}
            raise ValueError("before action loop")
        self.rt.tick = defer_then_fail
        sleeps = self.run_for_sleeps(2)
        self.assertTrue(any("before action loop" in line for line in self.logs))
        self.assertEqual(sleeps, [1.0, 30.0])

    def test_run_quickly_retries_error_after_deferred_action(self):
        def defer_then_fail():
            self.rt.waited = 1
            raise ValueError("after action loop")
        self.rt.tick = defer_then_fail
        sleeps = self.run_for_sleeps(1)
        self.assertTrue(any("after action loop" in line for line in self.logs))
        self.assertEqual(sleeps, [1.0])


class RealTickRunTests(unittest.TestCase):
    """The real tick, alone and through run, with every dependency a fake: the store, herdr, the team's
    files, the clock and sleep. Each acting herdr call stamps last_action from the same counting clock that
    stamps observations, so an action always follows the observation it was planned from."""

    def setUp(self):
        from itertools import count
        from unittest.mock import patch
        from codeteam2 import scheduler
        self.team = FakeTeam("/fake-team", ["a", "b", "c"])
        self.team.dir = FakePath()
        self.team.poll_s = 30.0
        self.herdr = FakeHerdr({"a": "idle", "b": "idle", "c": "idle"})
        self.herdr.ensure_server = lambda _log: None
        self.store = FakeStore()
        self.logs = []
        self.rt = Runtime(self.team, log=self.logs.append, herdr=self.herdr, store=self.store)
        self.rt.workspace = lambda create=True: "w1"
        self.rt.manifest_mtime = lambda: None
        self.rt.transcript = lambda rec: None
        clock = count(2_000_000_000)
        self.now = lambda: float(next(clock))
        for target, name in ((scheduler, "ts"), (scheduler.runtime_observe.time, "monotonic")):
            p = patch.object(target, name, self.now)
            p.start()
            self.addCleanup(p.stop)
        self.herdr.last_action = 0.0
        for name in ("agent_prompt", "pane_run", "pane_close", "pane_rename", "agent_rename"):
            def action(*args, _original=getattr(self.herdr, name), **kwargs):
                result = _original(*args, **kwargs)
                self.herdr.last_action = self.now()
                return result
            setattr(self.herdr, name, action)
        self.ids = [self.store.add("general", "Orc", "REQUEST", f"Coord-{k}", k, f"for {k}") for k in "abc"]

    def test_run_delivers_three_due_messages_in_three_ticks_with_quick_pauses(self):
        from unittest.mock import patch
        from codeteam2 import scheduler
        a, b, c = self.ids

        class StopRun(Exception):
            pass

        pauses = []
        def sleep(seconds):
            pauses.append(seconds)
            if len(pauses) == 3:
                raise StopRun()

        plans = [[("deliver", "a", (a,)), ("deliver", "b", (b,)), ("deliver", "c", (c,))],
                 [("deliver", "b", (b,)), ("deliver", "c", (c,))],
                 [("deliver", "c", (c,))]]
        with (patch.object(scheduler.runtime_run, "open", create=True),
              patch.object(scheduler.runtime_run.fcntl, "flock"),
              patch.object(scheduler.runtime_tick, "plan", side_effect=plans),
              patch.object(scheduler.runtime_run.time, "sleep", side_effect=sleep),
              self.assertRaises(StopRun)):
            self.rt.run()
        self.assertEqual([p[0] for p in self.herdr.prompts], ["a", "b", "c"])
        self.assertEqual([self.store.get(m)["state"] for m in self.ids], ["delivered"] * 3)
        self.assertEqual(pauses, [1.0, 1.0, 30.0])
        self.assertEqual([line for line in self.logs if "tick error" in line], [])

    def test_tick_records_deferred_actions_then_clears_count(self):
        from unittest.mock import patch
        from codeteam2 import scheduler
        a, b, _ = self.ids
        with patch.object(scheduler.runtime_tick, "plan", side_effect=[[("deliver", "a", (a,)), ("deliver", "b", (b,))],
                                                          [("deliver", "b", (b,))]]):
            self.rt.tick()
            self.assertEqual([p[0] for p in self.herdr.prompts], ["a"])
            self.assertEqual(self.rt.waited, 1)
            self.rt.tick()
        self.assertEqual([p[0] for p in self.herdr.prompts], ["a", "b"])
        self.assertEqual(self.rt.waited, 0)
