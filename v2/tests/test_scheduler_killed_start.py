"""codeteam v2 tests: a start killed part way leaves records the loop recovers from."""
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace

from conftest import DiskTeam, FakeHerdr, integration_only  # noqa: E402
from codeteam2.scheduler import Runtime  # noqa: E402
from codeteam2.store import Store  # noqa: E402


# integration: setUp builds a real DiskTeam state file in a temp folder and a real SQLite Store
@integration_only
class KilledStartTests(unittest.TestCase):
    def setUp(self):
        from codeteam2 import cli
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        self.team = DiskTeam(self.d.name, ["a", "b"])
        self.team.render_roles = lambda: None
        self.team.approve_dirs = lambda: 0
        self.team.halted = lambda: False
        for s in self.team.sessions():
            s.kind = "staff"
        self.herdr = FakeHerdr({"a": "absent", "b": "absent"})
        self.herdr.ensure_server = lambda _: False
        self.store = Store(Path(self.d.name) / "m.db")
        self.addCleanup(self.store.db.close)
        self.logs = []
        self.rt = Runtime(self.team, log=self.logs.append, herdr=self.herdr, store=self.store)
        self.rt.workspace = lambda create=True: "w1"
        self.cmd_up = cli.cmd_up
        self.args = SimpleNamespace(if_was_up=False, loop_only=False, targets=[], resume=False, no_loop=True)

    def test_killed_start_reader_sees_complete_record(self):
        import threading
        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first prompt")
        snapshots = []
        finished = threading.Event()
        write_script = self.team.write_launch_script

        def read_state():
            snapshots.append(self.team.load_state())
            finished.set()

        reader = threading.Thread(target=read_state)

        def start_reader(*args, **kwargs):
            reader.start()
            finished.wait(0.25)
            return write_script(*args, **kwargs)

        self.team.write_launch_script = start_reader
        self.rt.start(self.team.session("a"), self.team.load_state())
        reader.join(timeout=2)
        self.assertFalse(reader.is_alive())
        self.assertEqual(snapshots[0].get("a", {}).get("sid"), "sid-1")
        self.assertEqual(snapshots[0]["a"].get("startup_mids"), [mid])
        self.assertEqual(self.store.get(mid)["state"], "delivered")

    def test_killed_start_during_pane_setup_allows_retry(self):
        from unittest import mock
        session = self.team.session("a")
        with mock.patch.object(self.rt, "ensure_pane", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.rt.start(session, self.team.load_state())
        self.assertFalse(self.team.load_state().get("a", {}).get("starting_at"))
        self.assertTrue(self.rt.start(session, self.team.load_state()))
        self.assertEqual([pane for pane, _ in self.herdr.runs], ["p-a"])

    def test_start_clears_wake_request(self):
        # plan starts a session again while its wake_requested is set (the missing-agent check's resume):
        # the start clearing it is what keeps that to one start.
        self.team.save_state({"a": {"wake_requested": 1000.0, "sid": "sid-old"}})
        self.assertTrue(self.rt.start(self.team.session("a"), self.team.load_state(), resume=True))
        self.assertIsNone(self.team.load_state()["a"]["wake_requested"])

    def test_killed_start_up_persists_first_staff(self):
        from unittest import mock

        class Clock:
            # up_start waits up to START_STAGGER_S behind a's start before b's: sleep moves this clock instead.
            t = 1000.0

            def now(self):
                return self.t

            def sleep(self, s):
                self.t += s

        def run(pane, command):
            if pane == "p-b":
                raise KeyboardInterrupt()
            self.herdr.runs.append((pane, command))

        clock = Clock()
        self.herdr.pane_run = run
        with mock.patch("codeteam2.scheduler.ts", clock.now), mock.patch("codeteam2.up_start.time.sleep", clock.sleep):
            with self.assertRaises(KeyboardInterrupt):
                self.cmd_up(self.team, self.rt, self.args)
        record = self.team.load_state().get("a", {})
        self.assertTrue(record.get("starting_at"))
        self.assertEqual(record.get("sid"), "sid-1")

    def test_killed_start_with_mail_is_recovered(self):
        from unittest import mock
        from codeteam2 import scheduler
        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first prompt")
        self.herdr.pane_run = lambda *_: (_ for _ in ()).throw(KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):
            self.rt.start(self.team.session("a"), self.team.load_state())
        record = self.team.load_state().get("a", {})
        self.assertTrue(record.get("starting_at"))
        self.assertEqual(record.get("startup_mids"), [mid])
        self.assertEqual(self.store.get(mid)["state"], "delivered")
        (self.team.dir / "down").write_text("down")
        with mock.patch.object(scheduler, "ts", return_value=record["starting_at"] + scheduler.START_GRACE_S + 1):
            self.rt.tick()
        self.assertEqual(self.store.get(mid)["state"], "queued")

    def test_killed_start_later_up_refuses_recent_start(self):
        self.team.save_state({"a": {"starting_at": time.time() - 10, "sid": "sid-existing"}})
        self.args.targets = ["a"]
        self.cmd_up(self.team, self.rt, self.args)
        self.assertEqual(self.herdr.runs, [])
        self.assertTrue(any("Coord-a: started" in line and "not started again" in line for line in self.logs))

    def test_killed_start_stale_tick_does_not_overwrite_start(self):
        newer = {"starting_at": time.time(), "sid": "sid-other", "startup_mids": []}
        self.rt.backup = lambda st, now: self.team.save_state({"a": newer.copy()})
        self.rt.tick()
        self.assertEqual(self.team.load_state().get("a", {}).get("sid"), "sid-other")
        self.assertEqual(self.team.load_state()["a"]["starting_at"], newer["starting_at"])
        self.assertEqual(self.herdr.runs, [])

    def test_tick_clears_saved_stop_after_exit(self):
        self.team.save_state({"a": {"status": "idle", "stopping_at": 1234567890.0,
                                    "exit_confirmed": True}})
        self.rt.tick()
        self.assertIsNone(self.team.load_state()["a"]["stopping_at"])

    def test_tick_preserves_interleaved_cli_stop_record(self):
        self.herdr.status["a"] = "idle"
        self.team.save_state({"a": {"status": "idle", "stopping_at": None, "exit_confirmed": True}})
        self.rt.backup = lambda st, now: self.team.update_state(
            "a", {"stopping_at": 1234567890.0, "exit_confirmed": False, "stop_reason": "sleep"})
        self.rt.tick()
        record = self.team.load_state()["a"]
        self.assertEqual(record["stopping_at"], 1234567890.0)
        self.assertIs(record["exit_confirmed"], False)
        self.assertEqual(record["stop_reason"], "sleep")

    def test_tick_preserves_interleaved_cli_drop(self):
        from codeteam2 import cli
        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "task")
        self.store.mark(mid, "delivered")
        self.herdr.status["a"] = "idle"
        self.team.save_state({"a": {"status": "idle", "awaiting_turn": True, "last_mids": [mid],
                                    "last_mid": mid, "delivered_at": time.time()}})
        self.rt.backup = lambda st, now: cli.cmd_drop(
            self.team, self.rt, SimpleNamespace(ids=[str(mid)], note=None))
        self.rt.tick()
        record = self.team.load_state()["a"]
        self.assertEqual(self.store.get(mid)["state"], "dropped")
        self.assertEqual(record["last_mids"], [])
        self.assertIs(record["awaiting_turn"], False)

    def test_sleep_preserves_interleaved_tick_fields(self):
        from codeteam2 import cli
        self.herdr.status["a"] = "idle"
        self.team.save_state({"a": {"status": "idle", "awaiting_turn": True, "delivered_seq": 1}})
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

    def test_killed_start_real_team_save_preserves_newer_start_and_wake(self):
        from codeteam2.team import Team
        team = object.__new__(Team)
        team.dir = Path(self.d.name)
        team.save_state({"a": {"sid": "new", "starting_at": 200, "startup_mids": [7], "wake_requested": 300}})
        team.save_state({"a": {"sid": "old", "starting_at": 100, "startup_mids": [3], "wake_requested": 150,
                               "status": "absent"}})
        rec = team.load_state()["a"]
        self.assertEqual((rec.get("sid"), rec.get("starting_at"), rec.get("startup_mids"),
                          rec.get("wake_requested"), rec.get("status")), ("new", 200, [7], 300, "absent"))

    def test_killed_start_real_team_save_moves_newer_start_whole(self):
        from codeteam2.team import Team
        team = object.__new__(Team)
        team.dir = Path(self.d.name)
        team.save_state({"a": {"sid": "old", "starting_at": 100, "first_turn_seen": False,
                               "startup_mids": [3], "awaiting_turn": False, "last_mids": [],
                               "wake_requested": None, "status": "idle"}})
        base = team.load_state()
        st = {"a": {**base["a"], "first_turn_seen": True, "startup_mids": [], "status": "working"}}
        team.save_state({"a": {"sid": "new", "starting_at": 200, "first_turn_seen": False,
                               "startup_mids": [7], "awaiting_turn": False, "last_mids": [],
                               "wake_requested": None, "status": "starting"}})
        team.save_state(st, base)
        rec = team.load_state()["a"]
        self.assertEqual((rec["sid"], rec["starting_at"], rec["first_turn_seen"], rec["startup_mids"],
                          rec["awaiting_turn"], rec["last_mids"], rec["wake_requested"], rec["status"]),
                         ("new", 200, False, [7], False, [], None, "working"))

    def cancelled_resume_on_disk(self):
        """A start (S=1000) whose missing-agent resume was asked at 1030 and whose exit confirm_exit cancelled."""
        self.team.save_state({"a": {"sid": "sid-a", "starting_at": 1000.0, "first_turn_seen": True,
                                    "agents_checked": 1000.0, "agents_resumed": 1000.0, "agents_resume": True,
                                    "wake_requested": 1030.0, "agents_missing": ["x"], "stopping_at": None,
                                    "stop_reason": "agents", "bg_until": 1600.0}})

    def check_and_save(self, wake_after_load=None):
        from codeteam2.check_agents import check_agents
        st = self.team.load_state()
        if wake_after_load is not None:
            self.team.update_state("a", {"wake_requested": wake_after_load})    # `codeteam2 launch` meanwhile
        check_agents(self.rt, {"a": self.team.session("a")}, {"a": "idle"}, st, 1060.0, set())
        self.team.save_state(st)
        return self.team.load_state()["a"]

    def test_a_cancelled_resume_s_wake_stays_cleared_after_the_save(self):
        # A wake left on disk would start the staff session with nothing asking.
        self.cancelled_resume_on_disk()
        rec = self.check_and_save()
        self.assertIsNone(rec["wake_requested"])
        self.assertIs(rec["agents_resume"], False)

    def test_a_wake_asked_after_the_load_survives_a_cancelled_resume(self):
        self.cancelled_resume_on_disk()
        rec = self.check_and_save(wake_after_load=1500.0)
        self.assertEqual(rec["wake_requested"], 1500.0)

    def test_killed_start_gap_wake_only_merge(self):
        from codeteam2.team import Team
        team = object.__new__(Team)
        team.dir = Path(self.d.name)
        team.save_state({"a": {"starting_at": 100, "wake_requested": 200}})
        team.save_state({"a": {"starting_at": 100, "wake_requested": 120}})
        self.assertEqual(team.load_state()["a"]["wake_requested"], 200)

    def test_killed_start_gap_launch_keeps_concurrent_other_record(self):
        from codeteam2.cli import cmd_launch
        self.team.session("a").kind = "lane"
        observe = self.rt.observe
        newer = {"sid": "other-process", "starting_at": time.time()}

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

    def test_killed_start_gap_stale_tick_does_not_close_new_start_pane(self):
        now = time.time()
        self.team.save_state({"a": {"status": "absent", "starting_at": now - 1000,
                                    "close_pane_at": now - 1, "sid": "old"}})
        load = self.team.load_state
        first = [True]

        def load_then_start():
            st = load()
            if first[0]:
                first[0] = False
                self.team.save_state({"a": {"starting_at": now, "sid": "new"}})
            return st

        self.team.load_state = load_then_start
        self.rt.tick()
        self.assertFalse(self.herdr.closed)
        self.assertEqual(load()["a"]["sid"], "new")

    def test_killed_start_dropped_mail_not_in_prompt_or_record(self):
        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "dropped task")
        pending = self.store.pending

        def drop_after_read(*args, **kwargs):
            messages = pending(*args, **kwargs)
            self.store.mark(mid, "dropped", "dropped before delivery")
            return messages

        self.store.pending = drop_after_read
        self.rt.start(self.team.session("a"), self.team.load_state())
        self.assertNotIn("dropped task", self.team.launched[1] or "")
        self.assertNotIn(mid, self.team.load_state().get("a", {}).get("startup_mids", []))
        self.assertEqual(self.store.get(mid)["state"], "dropped")
