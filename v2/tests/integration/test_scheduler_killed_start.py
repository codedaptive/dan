# codechi:test zit
"""codeteam v2 tests: a start killed part way leaves records the loop recovers from."""
import unittest

import pytest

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
        self.team.session("a").kind = "transient"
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

    def test_killed_start_during_terminal_run_allows_retry(self):
        from unittest import mock
        session = self.team.session("a")
        terminals = self.rt.terminals
        with mock.patch.object(terminals, "run", side_effect=KeyboardInterrupt):
            with self.assertRaises(KeyboardInterrupt):
                self.rt.start(session, self.team.load_state())
        self.assertEqual(terminals.list(), [])
        with mock.patch.object(loop.clock, "now", return_value=loop.clock.now() + START_GRACE_S + 1):
            self.assertTrue(self.rt.start(session, self.team.load_state()))
        self.assertEqual([term.name for term in terminals.list()], ["a"])
        self.assertEqual(self.team.load_state()["a"]["address"], terminals.list()[0].address)

    def test_start_clears_wake_request(self):
        # plan starts a session again while its wake_requested is set (the missing-agent check's resume):
        # the start clearing it is what keeps that to one start.
        self.team.save_state({"a": {"wake_requested": 1000.0, "sid": "sid-old"}})
        self.assertTrue(self.rt.start(self.team.session("a"), self.team.load_state(), resume=True))
        self.assertIsNone(self.team.load_state()["a"]["wake_requested"])

    def test_killed_start_with_mail_is_recovered(self):
        from unittest import mock

        self.team.session("a").kind = "transient"
        mid = self.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first prompt")
        with mock.patch.object(self.rt.terminals, "run", side_effect=KeyboardInterrupt):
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
        self.assertEqual(self.rt.terminals.list(), [])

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
        _, _, team.ports = team_inputs(team.dir, env={"HOME": str(team.dir)})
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
        _, _, team.ports = team_inputs(team.dir, env={"HOME": str(team.dir)})
        team.save_state({"a": {"starting_at": 100, "wake_requested": 200}})
        team.save_state({"a": {"starting_at": 100, "wake_requested": 120}})
        self.assertEqual(team.load_state()["a"]["wake_requested"], 200)

    def test_killed_start_dropped_mail_not_in_prompt_or_record(self):
        self.team.session("a").kind = "transient"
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


@pytest.mark.parametrize(
    "case,expected_reason",
    [("first", "mail"), ("ended", "mail"), ("live", None), ("finished", "mail"),
     ("swap", "swap"), ("stored_reason", "restart"), ("no_terminals", None),
     ("mail", "mail"), ("mail_lost_run", "mail"), ("grace_end", None)],
)
def test_runtime_start_records_terminal(case, expected_reason):
    from copy import deepcopy
    from dataclasses import replace
    from dan.scheduler.record_end import record_end
    from dan.scheduler.record_start import record_start
    from dan.scheduler.runtime import Runtime

    setup = KilledStartSetup()
    setup.setUp()
    team, rt = setup.team, setup.rt
    seat = team.session("a")
    if case in ("mail", "mail_lost_run"):
        seat.kind = "transient"
    terminals = rt.ports.open_terminals({})
    inputs = []
    terminals.set_input(lambda address, text: inputs.append((address, text)))
    old_address = None
    if case in ("ended", "live", "finished", "mail_lost_run", "grace_end"):
        old = terminals.run("a", str(seat.cwd), ["bash", "old.sh"])
        old_address = old.address
        record = {}
        started_at = rt.clock.now() - START_GRACE_S / 2 if case == "grace_end" else 100.0
        record_start(record, old_address, started_at, "old", None)
        if case == "mail_lost_run":
            mid = setup.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first prompt")
            record["deliveries"] = [{"mid": mid, "address": old_address, "attempt": 1}]
        if case == "grace_end":
            record.update(starting_at=started_at, deliveries=[{"mid": 1, "address": old_address, "attempt": 1},
                                                             {"mid": 2, "address": old_address, "attempt": 2}])
        if case != "live":
            terminals.exit(old_address, 0)
        if case == "ended":
            record_end(record, 123.0, 0)
        team.save_state({"a": record})
    if case == "stored_reason":
        team.save_state({"a": {"start_reason": "restart"}})
    if case == "mail":
        mid = setup.store.add("general", "Orc", "REQUEST", "Coord-a", "a", "first prompt")
    if case == "no_terminals":
        rt = Runtime(team, replace(rt.ports, open_terminals=lambda _: None), setup.logs.append)
        assert rt.terminals is None
    else:
        assert rt.terminals is terminals
    state = team.load_state()
    before = deepcopy(state)
    if case in ("swap", "stored_reason"):
        started = rt.start(seat, state, reason="swap")
    else:
        started = rt.start(seat, state)
    if case in ("mail_lost_run", "grace_end"):
        lines = [line for line in setup.logs if line.startswith("run end ")]
        assert len(lines) == 1
        assert "Coord-a" in lines[0] and f"at {old_address}:" in lines[0]
        assert "ended_at 1800000000.0" in lines[0] and "exit code" not in lines[0]
        if case == "mail_lost_run":
            assert ", delivered 1" in lines[0] and ", redelivered 0" in lines[0]
        else:
            assert ", delivered 2" in lines[0] and ", redelivered 1" in lines[0]
    if case == "grace_end":
        assert started is False
        saved = team.load_state()["a"]
        assert saved["ended_at"] == 1_800_000_000.0
        assert "deliveries" not in saved
        assert (saved["delivered_count"], saved["redelivered_count"]) == (2, 1)
        assert state["a"]["ended_at"] == 1_800_000_000.0
        assert "deliveries" not in state["a"]
        assert rt.start(seat, state) is False
        assert len([line for line in setup.logs if line.startswith("run end ")]) == 1
    elif case in ("live", "no_terminals"):
        assert started is False
        assert team.load_state() == before
        assert terminals.list() == ([old] if case == "live" else [])
    else:
        assert started is True
        listed = terminals.list()
        assert len(listed) == 1
        term = terminals.get(listed[0].address)
        assert (term.name, term.cwd, term.argv) == ("a", str(seat.cwd), ("bash", str(team.dir / "launch.sh")))
        zone = "transient" if case in ("mail", "mail_lost_run") else "staff"
        assert term.labels == {"dan.team": "fake", "dan.seat": "a", "dan.zone": zone,
                               "herdr.space": "fake", "herdr.tab": "fake.Staff"}
        record = team.load_state()["a"]
        assert record["address"] == term.address
        assert record["ended_at"] is None
        assert record["previous_address"] == old_address
        assert record["reason"] == expected_reason
        assert "start_reason" not in record
        if case in ("mail", "mail_lost_run"):
            expected_deliveries = [{"mid": mid, "address": listed[0].address, "attempt": 1}]
            assert record["deliveries"] == expected_deliveries
            assert state["a"]["deliveries"] == expected_deliveries
        if old_address is not None:
            assert term.address != old_address
    assert inputs == []
