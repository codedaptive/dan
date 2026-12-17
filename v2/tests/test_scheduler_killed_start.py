# codechi:test rit
"""codeteam v2 tests: a start killed part way leaves records the loop recovers from."""
import unittest

from dan.model.scheduler import START_GRACE_S
from dan.testing import scheduler as loop

from loop_support import KilledStartSetup


class KilledStartTests(KilledStartSetup, unittest.TestCase):

    def test_start_logs_approve_dirs_warning(self):
        self.team.approve_dirs = lambda warn=None: (warn and warn("trust: X"), 0)[1]
        self.rt.start(self.team.session("a"), self.team.load_state())
        self.assertIn("trust: X", self.logs)

    def test_killed_start_reader_sees_complete_record(self):
        import threading
        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first prompt")
        snapshots = []
        probed = threading.Event()
        contention = []
        files = self.team.ports.files
        lock = files.lock

        def probe(path, **options):
            if threading.current_thread() is reader:
                token = lock(path, timeout=0, **options)
                contention.append((path, token))
                probed.set()
                if token is not None:
                    return token
            return lock(path, **options)

        files.lock = probe
        self.addCleanup(setattr, files, "lock", lock)
        write_script = self.team.write_launch_script

        def read_state():
            snapshots.append(self.team.load_state())
            probed.set()

        reader = threading.Thread(target=read_state)

        def start_reader(*args, **kwargs):
            reader.start()
            probed.wait()
            self.assertEqual(contention, [(self.team.dir / "state.lock", None)])
            return write_script(*args, **kwargs)

        self.team.write_launch_script = start_reader
        self.rt.start(self.team.session("a"), self.team.load_state())
        reader.join()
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

    def test_killed_start_with_mail_is_recovered(self):
        from unittest import mock

        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first prompt")
        self.herdr.pane_run = lambda *_: (_ for _ in ()).throw(KeyboardInterrupt())
        with self.assertRaises(KeyboardInterrupt):
            self.rt.start(self.team.session("a"), self.team.load_state())
        record = self.team.load_state().get("a", {})
        self.assertTrue(record.get("starting_at"))
        self.assertEqual(record.get("startup_mids"), [mid])
        self.assertEqual(self.store.get(mid)["state"], "delivered")
        loop.write(self.team.dir / "down", "down")
        with mock.patch.object(loop.clock, "now", return_value=record["starting_at"] + START_GRACE_S + 1):
            self.rt.tick()
        self.assertEqual(self.store.get(mid)["state"], "queued")

    def test_killed_start_stale_tick_does_not_overwrite_start(self):
        newer = {"starting_at": loop.clock.now(), "sid": "sid-other", "startup_mids": []}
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

    def test_killed_start_real_team_save_preserves_newer_start_and_wake(self):
        from dan.team.team import Team
        team = object.__new__(Team)
        team.dir = loop.root
        from dan.testing.team import team_inputs
        _, _, team.ports = team_inputs(team.dir)
        team.save_state({"a": {"sid": "new", "starting_at": 200, "startup_mids": [7], "wake_requested": 300}})
        team.save_state({"a": {"sid": "old", "starting_at": 100, "startup_mids": [3], "wake_requested": 150,
                               "status": "absent"}})
        rec = team.load_state()["a"]
        self.assertEqual((rec.get("sid"), rec.get("starting_at"), rec.get("startup_mids"),
                          rec.get("wake_requested"), rec.get("status")), ("new", 200, [7], 300, "absent"))

    def cancelled_resume_on_disk(self):
        """A start (S=1000) whose missing-agent resume was asked at 1030 and whose exit confirm_exit cancelled."""
        self.team.save_state({"a": {"sid": "sid-a", "starting_at": 1000.0, "first_turn_seen": True,
                                    "agents_checked": 1000.0, "agents_resumed": 1000.0, "agents_resume": True,
                                    "wake_requested": 1030.0, "agents_missing": ["x"], "stopping_at": None,
                                    "stop_reason": "agents", "bg_until": 1600.0}})

    def check_and_save(self, wake_after_load=None):
        from dan.team.check_agents import check_agents
        st = self.team.load_state()
        if wake_after_load is not None:
            self.team.update_state("a", {"wake_requested": wake_after_load})    # `codeteam2 launch` meanwhile
        check_agents(self.team.ports.files, self.team.dir / "turn", self.rt, {"a": self.team.session("a")}, {"a": "idle"}, st, 1060.0, set())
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
        from dan.team.team import Team
        team = object.__new__(Team)
        team.dir = loop.root
        from dan.testing.team import team_inputs
        _, _, team.ports = team_inputs(team.dir)
        team.save_state({"a": {"starting_at": 100, "wake_requested": 200}})
        team.save_state({"a": {"starting_at": 100, "wake_requested": 120}})
        self.assertEqual(team.load_state()["a"]["wake_requested"], 200)

    def test_killed_start_gap_stale_tick_does_not_close_new_start_pane(self):
        now = loop.clock.now()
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
