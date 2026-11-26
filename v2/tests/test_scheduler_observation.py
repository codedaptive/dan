"""codeteam v2 tests: how fresh the loop's observation of herdr is, against a fake herdr and a real Store."""
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

from conftest import DiskTeam, FakeHerdr, integration_only  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from codeteam2.store import Store  # noqa: E402


# The shared setUp for ObservationFreshnessTests and ObservationFreshnessIntegrationTests; it opens a real SQLite Store, so both are integration.
class ObservationFreshnessFixture:
    def setUp(self):
        from unittest.mock import patch
        from itertools import count
        from codeteam2 import scheduler
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.team = DiskTeam(self.d.name, ["a", "b"])
        self.team.halted = lambda: False
        self.herdr = FakeHerdr({"a": "idle", "b": "idle", "other-team": "working"})
        self.store = Store(Path(self.d.name) / "m.db")
        self.addCleanup(self.store.db.close)
        self.rt = Runtime(self.team, log=lambda *_: None, herdr=self.herdr, store=self.store)
        self.rt.workspace = lambda create=True: "w1"
        clock = count(2000000000)
        self.now = lambda: float(next(clock))
        self.clock_patch = patch.object(scheduler, "ts", self.now)
        self.clock_patch.start()
        self.addCleanup(self.clock_patch.stop)
        self.monotonic_patch = patch.object(scheduler.runtime_observe.time, "monotonic", self.now)
        self.monotonic_patch.start()
        self.addCleanup(self.monotonic_patch.stop)


@integration_only
class ObservationFreshnessTests(ObservationFreshnessFixture, unittest.TestCase):
    def test_observe_only_gets_own_labelled_agents(self):
        panes = self.herdr.panes
        def measured_panes(ws):
            return [dict(p, workspace_id=ws, terminal_id="term_x", agent="claude", agent_status="idle")
                    for p in panes(ws)]
        self.herdr.panes = measured_panes
        result = self.rt.observe("w1")
        self.assertEqual(self.herdr.list_calls, 0)
        self.assertEqual(self.herdr.pane_calls, ["w1"])
        self.assertEqual(self.herdr.get_calls, ["p-a", "p-b"])
        self.assertEqual(result["a"], ("idle", "p-a", 1, None, "t-a"))

    def test_observe_skips_measured_bare_pane(self):
        self.herdr.panes = lambda ws: [
            {"workspace_id": "w1", "pane_id": "p-a", "tab_id": "w1:t1", "terminal_id": "term_x",
             "label": "a", "agent_status": "unknown"}]
        self.herdr.status["a"] = "absent"
        result = self.rt.observe("w1")
        self.assertEqual(self.herdr.list_calls, 0)
        self.assertEqual(self.herdr.get_calls, [])
        self.assertEqual(result["a"], ("absent", "p-a", None))

    def test_observe_gets_legacy_pane_without_agent_keys(self):
        result = self.rt.observe("w1")
        self.assertIn("p-a", self.herdr.get_calls)
        self.assertEqual(result["a"], ("idle", "p-a", 1, None, "t-a"))

    def test_observe_agent_not_found_is_absent(self):
        self.herdr.status["a"] = "absent"
        result = self.rt.observe("w1")
        self.assertIn("p-a", self.herdr.get_calls)
        self.assertEqual(result["a"], ("absent", "p-a", None))

    def test_observe_other_agent_error_propagates(self):
        from codeteam2.herdr import HerdrError
        def fail(target):
            raise HerdrError("server_error")
        self.herdr.agent_get = fail
        with self.assertRaises(HerdrError) as raised:
            self.rt.observe("w1")
        self.assertEqual(raised.exception.code, "server_error")

    def test_observe_renames_one_then_rereads_and_next_call_renames_second(self):
        names = {"p-a": "old-a", "p-b": "old-b"}
        renames = []
        rows = self.herdr._agent_rows
        self.herdr._agent_rows = lambda: [dict(row, name=names.get(row["pane_id"], row["name"])) for row in rows()]
        original_get = self.herdr.agent_get
        def get(target):
            return dict(original_get(target), name=names[target], state_change_seq=len(renames) + 1)
        def rename(target, name):
            renames.append((target, name))
            names[target] = name
        self.herdr.agent_get = get
        self.herdr.agent_rename = rename
        result = self.rt.observe("w1")
        self.assertEqual(renames, [("p-a", "a")])
        self.assertEqual(self.herdr.pane_calls, ["w1", "w1"])
        self.assertEqual(self.herdr.get_calls, ["p-a", "p-b", "p-a", "p-b"])
        self.assertEqual(result["a"][2], 2)
        self.rt.observe("w1")
        self.assertEqual(renames, [("p-a", "a"), ("p-b", "b")])

    def test_observe_rereads_after_failed_rename(self):
        from codeteam2.herdr import HerdrError
        original_get = self.herdr.agent_get
        self.herdr.agent_get = lambda target: dict(original_get(target), name="wrong")
        def fail(target, name):
            raise HerdrError("rename_failed")
        self.herdr.agent_rename = fail
        self.rt.observe("w1")
        self.assertEqual(self.herdr.pane_calls, ["w1", "w1"])
        self.assertEqual(self.herdr.get_calls, ["p-a", "p-b", "p-a", "p-b"])

    def test_obs_at_precedes_final_read_after_rename(self):
        reads = []
        panes = self.herdr.panes
        def read(ws):
            reads.append(self.now())
            return panes(ws)
        self.herdr.panes = read
        original_get = self.herdr.agent_get
        self.herdr.agent_get = lambda target: dict(original_get(target), name="wrong")
        self.rt.observe("w1")
        self.assertEqual(len(reads), 2)
        self.assertLess(reads[0], self.rt.obs_at)
        self.assertLess(self.rt.obs_at, reads[1])

    def track_actions(self):
        self.herdr.last_action = 0.0
        for name in ("agent_prompt", "pane_run", "pane_close", "pane_rename", "agent_rename"):
            original = getattr(self.herdr, name)
            def action(*args, _original=original, **kwargs):
                result = _original(*args, **kwargs)
                self.herdr.last_action = self.now()
                return result
            setattr(self.herdr, name, action)

    def test_tick_defers_second_delivery_when_wall_clock_steps_backward(self):
        from unittest.mock import patch
        import importlib
        from codeteam2 import herdr, scheduler
        herdr_run = importlib.import_module("codeteam2.herdr.herdr_run")
        scheduler_ts = importlib.import_module("codeteam2.scheduler.ts")

        wall = [1_000_000.0]
        monotonic = [100.0]
        client = herdr.Herdr("scratch")
        self.herdr.last_action = client.last_action
        prompt = self.herdr.agent_prompt

        def command(argv, **kwargs):
            wall[0] = 996_400.0
            monotonic[0] += 1.0
            return SimpleNamespace(returncode=0, stdout='{"result": {}}', stderr="")

        def acting_prompt(target, text, **kwargs):
            client.run("agent", "prompt", target, text)
            self.herdr.last_action = client.last_action
            prompt(target, text, **kwargs)

        self.herdr.agent_prompt = acting_prompt
        a = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first")
        b = self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "second")
        with (patch.object(scheduler, "ts", lambda: wall[0]),
              patch.object(scheduler_ts.time, "time", lambda: wall[0]),
              patch.object(scheduler.runtime_observe.time, "monotonic", lambda: monotonic[0]),
              patch.object(herdr_run.subprocess, "run", side_effect=command),
              patch.object(scheduler.runtime_tick, "plan", side_effect=[
                  [("deliver", "a", (a,)), ("deliver", "b", (b,))],
                  [("deliver", "b", (b,))]])):
            self.rt.tick()
            self.assertEqual([p[0] for p in self.herdr.prompts], ["a"])
            monotonic[0] = 102.0
            self.rt.tick()
        self.assertEqual([p[0] for p in self.herdr.prompts], ["a", "b"])

    def test_tick_records_when_a_session_last_worked(self):
        """D516: patrol's TEAM IDLE WITH WORK reads worked_at, set on each tick a session works and when it completes a
        turn shorter than one poll; a session seen only idle gets none."""
        self.herdr.status["a"] = "working"
        self.herdr.completions = {"b": 1}
        self.rt.tick()
        st = self.team.load_state()
        self.assertIsNotNone(st["a"].get("worked_at"))
        self.assertIsNone(st["b"].get("worked_at"))
        self.herdr.completions = {"b": 2}           # b ran a whole turn between two polls, still idle on both
        self.rt.tick()
        self.assertIsNotNone(self.team.load_state()["b"].get("worked_at"))

    def test_tick_close_waits_behind_earlier_close(self):
        self.track_actions()
        self.herdr.status.update(a="absent", b="absent")
        self.team.save_state({"a": {"status": "absent", "close_pane_at": 1},
                              "b": {"status": "absent", "close_pane_at": 1}})
        self.rt.tick()
        self.assertEqual(self.herdr.closed, ["p-a"])
        self.assertEqual(self.team.load_state()["b"]["close_pane_at"], 1)
        self.rt.tick()
        self.assertEqual(self.herdr.closed, ["p-a", "p-b"])

    def test_tick_alert_runs_after_action_but_later_delivery_waits(self):
        from unittest.mock import patch
        self.track_actions()
        calls = []
        def deliver(s, ids, st):
            calls.append(("deliver", s.key))
            self.herdr.agent_prompt(s.agent, "message")
        self.rt.deliver = deliver
        self.rt.alert = lambda s, minutes, st: calls.append(("alert", s.key))
        with patch("codeteam2.scheduler.runtime_tick.plan", return_value=[("deliver", "a", (1,)), ("alert", "a", 3),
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
        with patch("codeteam2.scheduler.runtime_tick.plan", return_value=[("deliver", "a", (1,)), ("starve", "b", 61, ("a",))]):
            self.rt.tick()
        self.assertEqual(calls, [("deliver", "a"), ("starve", "b", 61, ("a",))])

    def test_tick_without_last_action_runs_all_deliveries(self):
        from unittest.mock import patch
        a = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first")
        b = self.store.add("general", "Orc", "REQUEST", "Coord-b", "b", "second")
        with patch("codeteam2.scheduler.runtime_tick.plan", return_value=[("deliver", "a", (a,)), ("deliver", "b", (b,))]):
            self.rt.tick()
        self.assertEqual([p[0] for p in self.herdr.prompts], ["a", "b"])

    def test_tick_noop_delivery_does_not_hold_next_action(self):
        from unittest.mock import patch
        self.track_actions()
        calls = []
        def deliver(s, ids, st):
            calls.append(s.key)
            if s.key == "b":
                self.herdr.agent_prompt(s.agent, "message")
        self.rt.deliver = deliver
        with patch("codeteam2.scheduler.runtime_tick.plan", return_value=[("deliver", "a", (1,)), ("deliver", "b", (2,))]):
            self.rt.tick()
        self.assertEqual(calls, ["a", "b"])
        self.assertEqual([p[0] for p in self.herdr.prompts], ["b"])

    def test_start_uses_fresh_labelled_pane_after_ensure(self):
        def ensure(session, ws):
            self.herdr.panes = lambda workspace: [{"pane_id": "new-pane", "label": "a", "tab_id": "t1"}]
            return "old-pane"
        self.rt.ensure_pane = ensure
        self.rt.start(self.team.session("a"), {})
        self.assertEqual([pane for pane, _ in self.herdr.runs], ["new-pane"])

    def test_start_missing_label_raises_without_typing(self):
        from codeteam2.herdr import HerdrError
        def ensure(session, ws):
            self.herdr.panes = lambda workspace: []
            return "old-pane"
        self.rt.ensure_pane = ensure
        with self.assertRaises(HerdrError):
            self.rt.start(self.team.session("a"), {})
        self.assertEqual(self.herdr.runs, [])


# Integration: all four run ensure_lane_rendered against a lane folder on the real disk; two create it first.
@integration_only
class ObservationFreshnessIntegrationTests(ObservationFreshnessFixture, unittest.TestCase):
    def test_start_renders_roles_first_when_the_lane_folder_has_no_claude(self):
        # codeteam-jj #3802/#3803: a folder made by the lane's first message had no .claude, so its session exited.
        renders = []
        self.team.t.lane_dir = lambda key: Path(self.d.name) / "workcrews" / key
        (Path(self.d.name) / "workcrews" / "a").mkdir(parents=True)
        self.team.render_roles = lambda: renders.append(self.herdr.runs[:])
        self.rt.start(self.team.session("a"), {})
        self.assertEqual(renders, [[]])                     # rendered once, before anything ran in the pane
        self.assertEqual(len(self.herdr.runs), 1)

    def test_start_does_not_render_when_the_lane_folder_has_claude(self):
        renders = []
        self.team.t.lane_dir = lambda key: Path(self.d.name) / "workcrews" / key
        (Path(self.d.name) / "workcrews" / "a" / ".claude").mkdir(parents=True)
        self.team.render_roles = lambda: renders.append(1)
        self.rt.start(self.team.session("a"), {})
        self.assertEqual(renders, [])

    def test_a_render_error_never_stops_the_start(self):
        self.team.t.lane_dir = lambda key: Path(self.d.name) / "workcrews" / key
        def broken():
            raise RuntimeError("template missing")
        self.team.render_roles = broken
        self.rt.start(self.team.session("a"), {})
        self.assertEqual(len(self.herdr.runs), 1)

    def test_a_render_refusal_never_stops_the_start(self):
        self.team.t.lane_dir = lambda key: Path(self.d.name) / "workcrews" / key
        def refused():
            raise SystemExit("template missing")
        self.team.render_roles = refused
        lines = []
        self.rt.log = lines.append
        self.rt.start(self.team.session("a"), {})
        self.assertEqual(len(self.herdr.runs), 1)
        self.assertTrue(any(line.startswith("render roles for Coord-a: SystemExit:") for line in lines))
