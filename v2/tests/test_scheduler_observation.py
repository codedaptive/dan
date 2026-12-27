# codechi:test rit
"""codeteam v2 tests: how fresh the loop's observation of its seats is, against in-memory terminals, panes and mail."""
import unittest

from dan.scheduler import runtime_tick
from dan.scheduler.runtime import Runtime
from dan.testing import scheduler as loop
from dan.testing.scheduler_put_seat import put_seat

from loop_support import DiskTeam, FakeHerdr, make_runtime, seed_owned, starts_turns  # noqa: E402


class ObservationFreshnessFixture:
    def setUp(self):
        from itertools import count
        from unittest.mock import patch
        self.team = DiskTeam(loop.root, ["a", "b"])
        self.team.halted = lambda: False
        self.team.render_roles = lambda: None
        self.herdr = FakeHerdr({"a": "idle", "b": "idle"})
        seed_owned(self.herdr, self.team)
        self.store = loop.FakeStore()
        self.rt = make_runtime(self.team, log=lambda *_: None, herdr=self.herdr, store=self.store)
        self.terminals = self.rt.terminals
        self.address = {s.key: put_seat(self.rt, s, s.key) for s in self.team.sessions()}
        for address in self.address.values():
            self.terminals.report(address, "idle")
        clock = count(2000000000)
        self.now = lambda: float(next(clock))
        self.clock_patch = patch.object(loop.clock, "now", self.now)
        self.clock_patch.start()
        self.addCleanup(self.clock_patch.stop)
        self.monotonic_patch = patch.object(loop.clock, "monotonic", self.now)
        self.monotonic_patch.start()
        self.addCleanup(self.monotonic_patch.stop)


class ObservationFreshnessTests(ObservationFreshnessFixture, unittest.TestCase):
    def track_actions(self):
        self.herdr.last_action = 0.0
        prompt = self.herdr.agent_prompt
        def action(*args, **kwargs):
            prompt(*args, **kwargs)
            self.herdr.last_action = self.now()
        self.herdr.agent_prompt = action

    def test_tick_defers_second_delivery_when_wall_clock_steps_backward(self):
        from unittest.mock import patch
        wall = [1_000_000.0]
        monotonic = [100.0]
        self.herdr.last_action = 0.0
        sent = []

        def on_input(address, text):
            wall[0] = 996_400.0
            monotonic[0] += 1.0
            self.herdr.last_action = monotonic[0]
            sent.append(address)
            self.terminals.report(address, "working")

        self.terminals.set_input(on_input)
        a = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first")
        b = self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "second")
        with (patch.object(loop.clock, "now", lambda: wall[0]),
              patch.object(loop.clock, "monotonic", lambda: monotonic[0]),
              patch.object(runtime_tick, "plan", side_effect=[
                  [("deliver", "a", (a,)), ("deliver", "b", (b,))],
                  [("deliver", "b", (b,))]])):
            self.rt.tick()
            self.assertEqual(sent, [self.address["a"]])
            monotonic[0] = 102.0
            self.rt.tick()
        self.assertEqual(sent, [self.address["a"], self.address["b"]])

    def test_tick_records_when_a_session_last_worked(self):
        """D516: patrol's TEAM IDLE WITH WORK reads worked_at, set on each tick a session works and when it completes a
        turn shorter than one poll; a session seen only idle gets none."""
        self.terminals.report(self.address["a"], "working")
        self.terminals.report(self.address["b"], "working")
        self.terminals.report(self.address["b"], "idle")
        self.rt.tick()
        st = self.team.load_state()
        self.assertIsNotNone(st["a"].get("worked_at"))
        self.assertIsNone(st["b"].get("worked_at"))
        self.terminals.report(self.address["b"], "working")
        self.terminals.report(self.address["b"], "idle")
        self.rt.tick()
        self.assertIsNotNone(self.team.load_state()["b"].get("worked_at"))

    def test_tick_without_terminals_shows_every_seat_absent(self):
        from dataclasses import replace
        rt = Runtime(self.team, replace(self.rt.ports, open_terminals=lambda _env: None), log=lambda *_: None)
        _, status = rt.tick()
        self.assertEqual(status, {"a": "absent", "b": "absent"})
        saved = self.team.load_state()
        self.assertEqual([saved[k]["status"] for k in "ab"], ["absent", "absent"])
        self.assertEqual([saved[k]["ended_at"] for k in "ab"], [None, None])

    def test_tick_keeps_a_start_made_while_it_ran(self):
        self.terminals.exit(self.address["a"], 0)
        self.rt.ingest_v1_inboxes = lambda: self.rt.start(self.team.session("a"), self.team.load_state())
        self.rt.tick()
        live, = [t.address for t in self.terminals.list() if t.name == "a"]
        rec = self.team.load_state()["a"]
        self.assertEqual((rec["address"], rec["ended_at"], rec["previous_address"]), (live, None, self.address["a"]))

    def test_tick_alert_runs_after_action_but_later_delivery_waits(self):
        from unittest.mock import patch
        self.track_actions()
        calls = []
        def deliver(s, ids, st):
            calls.append(("deliver", s.key))
            self.herdr.agent_prompt(s.agent, "message")
        self.rt.deliver = deliver
        self.rt.alert = lambda s, minutes, st: calls.append(("alert", s.key))
        with patch("dan.scheduler.runtime_tick.plan", return_value=[("deliver", "a", (1,)), ("alert", "a", 3),
                                                            ("deliver", "b", (2,))]):
            self.rt.tick()
        self.assertEqual(calls, [("deliver", "a"), ("alert", "a")])

    def test_tick_starve_note_runs_after_action(self):
        # D550: like the blocked alert, the starve note types nothing into a pane, so it needs no fresh observation.
        from unittest.mock import patch
        self.track_actions()
        calls = []
        def deliver(s, ids, st):
            calls.append(("deliver", s.key))
            self.herdr.agent_prompt(s.agent, "message")
        self.rt.deliver = deliver
        self.rt.starve = lambda s, minutes, holders, st: calls.append(("starve", s.key, minutes, holders))
        with patch("dan.scheduler.runtime_tick.plan", return_value=[("deliver", "a", (1,)), ("starve", "b", 61, ("a",))]):
            self.rt.tick()
        self.assertEqual(calls, [("deliver", "a"), ("starve", "b", 61, ("a",))])

    def test_tick_without_last_action_runs_all_deliveries(self):
        from unittest.mock import patch
        a = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first")
        b = self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "second")
        sent = starts_turns(self.terminals)
        with patch("dan.scheduler.runtime_tick.plan", return_value=[("deliver", "a", (a,)), ("deliver", "b", (b,))]):
            self.rt.tick()
        self.assertEqual([address for address, _ in sent], [self.address["a"], self.address["b"]])

    def test_tick_noop_delivery_does_not_hold_next_action(self):
        from unittest.mock import patch
        self.track_actions()
        calls = []
        def deliver(s, ids, st):
            calls.append(s.key)
            if s.key == "b":
                self.herdr.agent_prompt(s.agent, "message")
        self.rt.deliver = deliver
        with patch("dan.scheduler.runtime_tick.plan", return_value=[("deliver", "a", (1,)), ("deliver", "b", (2,))]):
            self.rt.tick()
        self.assertEqual(calls, ["a", "b"])
        self.assertEqual([p[0] for p in self.herdr.prompts], ["b"])


class ObservationFreshnessIntegrationTests(ObservationFreshnessFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.terminals.exit(self.address["a"], 0)

    def running(self):
        return [t.name for t in self.terminals.list() if t.address not in self.address.values()]

    def test_start_renders_roles_first_when_the_session_cwd_has_no_claude(self):
        renders = []
        self.team.render_roles = lambda: renders.append(self.running())
        self.rt.start(self.team.session("a"), {})
        self.assertEqual(renders, [[]])
        self.assertEqual(self.running(), ["a"])

    def test_a_render_error_never_stops_the_start(self):
        def broken():
            raise RuntimeError("template missing")
        self.team.render_roles = broken
        self.rt.start(self.team.session("a"), {})
        self.assertEqual(self.running(), ["a"])

    def test_a_render_refusal_never_stops_the_start(self):
        def refused():
            raise SystemExit("template missing")
        self.team.render_roles = refused
        lines = []
        self.rt.log = lines.append
        self.rt.start(self.team.session("a"), {})
        self.assertEqual(self.running(), ["a"])
        self.assertTrue(any(line.startswith("render roles for Coord-a: SystemExit:") for line in lines))
