# codechi:test rit
"""Team idle notices respect holds, thresholds and deduplication across rounds."""
import json
import time
import unittest
from pathlib import Path

import pytest
from dan.model.patrol import WAKES
from dan.patrol.record import record
from dan.patrol.team_idle import team_idle
from dan.testing.patrol import patrol_inputs

NOW = 2_000_000_000.0
HOUR_AGO = NOW - 3700


class LandFolder:
    """An in-memory land folder with work order records, for team_idle."""

    def setUp(self):
        self.ports = patrol_inputs()
        self.land = Path("/land")
        self.ports.files.ensure_folder((self.land / "wo"))

    def wo(self, name, **rec):
        self.ports.files.write_text((self.land / "wo" / f"{name}.json"), json.dumps({"wo": name, "zone": "eventlog", **rec}))

    def line(self, status, st):
        return team_idle(self.ports.files, status, st, NOW, self.land)


@pytest.mark.parametrize("status, state, record, timed, expected, queue, held", [
    pytest.param({"Orc": "idle", "eventlog": "working"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": HOUR_AGO}}, {}, None, False, None, (), id="working"),
    pytest.param({"Orc": "idle", "eventlog": "blocked"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": HOUR_AGO}}, {}, None, False, None, (), id="blocked"),
    pytest.param({"Orc": "idle", "eventlog": "idle"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": NOW - 1800}}, {}, None, False, None, (), id="recent_work"),
    pytest.param({}, {}, {}, None, False, None, (), id="no_sessions"),
    pytest.param({"Orc": "idle"}, {}, {}, None, False, None, (), id="no_times"),
    pytest.param({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}},
                 {"held": {"because": "waiting for a ruling", "at": "2026-11-15T10:00:00-06:00"}}, None, False, None, (), id="wo_held"),
    pytest.param({"Orc": "idle", "Director": "working"},
                 {"Orc": {"state_since": HOUR_AGO}, "Director": {"state_since": HOUR_AGO}},
                 {}, {"Director"}, True, None, (), id="timed-working"),
    pytest.param({"Orc": "idle", "Director": "idle"},
                 {"Orc": {"state_since": HOUR_AGO}, "Director": {"state_since": HOUR_AGO, "worked_at": NOW - 60}},
                 {}, {"Director"}, True, None, (), id="timed-recent-work"),
    pytest.param({"Orc": "idle", "Director": "idle"},
                 {"Orc": {"state_since": HOUR_AGO}, "Director": {"state_since": NOW - 60}},
                 {}, {"Director"}, True, None, (), id="timed-recent-state"),
    pytest.param({"Orc": "idle", "Director": "working"},
                 {"Orc": {"state_since": HOUR_AGO}, "Director": {"state_since": HOUR_AGO}},
                 {}, None, False, None, (), id="untimed-working"),
    pytest.param({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}},
                 None, None, False, {"hold": True}, (), id="held_queue_without_work_order"),
    pytest.param({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}},
                 {"queued": "2026-11-15T04:39:00-06:00"}, None, False, {"hold": True}, (), id="held_queue_with_queued_order"),
    pytest.param({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}},
                 {"queued": "2026-11-15T04:39:00-06:00"}, None, False, {"hold": True}, ("eventlog",), id="held_queue_with_held_zone"),
])
def test_team_idle_without_idle_work(tmp_path, status, state, record, timed, expected, queue, held):
    ports = patrol_inputs(tmp_path)
    land = tmp_path / "land"
    ports.files.ensure_folder((land / "wo"))
    ports.files.ensure_folder((land / "queue"))
    if record is not None:
        ports.files.write_text((land / "wo" / "rework.json"), json.dumps({"wo": "rework", "zone": "eventlog", **record}))
    if queue is not None:
        ports.files.write_text((land / "queue" / "rework.json"), json.dumps(queue))
    kwargs = {} if timed is None else {"timed": frozenset(timed)}
    line = team_idle(ports.files, status, state, NOW, land, held=frozenset(held), **kwargs)
    if expected:
        assert line is not None and line.startswith("TEAM IDLE WITH WORK:")
    else:
        assert line is None


class TeamIdleTest(LandFolder, unittest.TestCase):
    def test_a_team_idle_an_hour_with_an_open_work_order_is_reported(self):
        self.wo("rework")
        out = self.line({"Orc": "idle", "eventlog": "absent"},
                        {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": NOW - 7200}})
        self.assertTrue(out.startswith("TEAM IDLE WITH WORK: no session of this team has worked since "))
        self.assertIn(time.strftime("%m-%d %H:%M", time.localtime(HOUR_AGO)), out)
        self.assertIn("while a work order is open (land/wo)", out)
        self.assertTrue(any(w in out for w in WAKES))

    def test_worked_at_comes_before_state_since(self):
        # A session put to sleep at 10 min ago had last worked 70 min ago: the team is idle since then.
        self.wo("rework")
        out = self.line({"Orc": "absent"}, {"Orc": {"state_since": NOW - 600, "worked_at": NOW - 4200}})
        self.assertIn(time.strftime("%m-%d %H:%M", time.localtime(NOW - 4200)), out)
        self.assertIsNone(self.line({"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200, "worked_at": NOW - 600}}))

    def test_no_open_work_is_not_reported(self):
        self.wo("waiting", queued="2026-11-15T10:00:00-06:00")
        self.wo("docs-stamp")
        self.ports.files.write_text((self.land / "wo" / "old.landed.json"), json.dumps({"wo": "old"}))
        self.ports.files.write_text((self.land / "wo" / "gone.retired.json"), json.dumps({"wo": "gone"}))
        self.assertIsNone(self.line({"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200}}))

    def test_the_line_is_the_same_for_the_whole_episode(self):
        self.wo("rework")
        st = {"Orc": {"state_since": HOUR_AGO}}
        first = self.line({"Orc": "idle"}, st)
        self.assertEqual(team_idle(self.ports.files, {"Orc": "idle"}, st, NOW + 5 * 3600, self.land), first)

class PatrolHeldTeamIdleTest(LandFolder, unittest.TestCase):
    def test_patrolheld_only_held_order_is_not_open_work(self):
        self.wo("rework")
        status, st = {"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}}
        self.assertIsNotNone(team_idle(self.ports.files, status, st, NOW, self.land))
        self.assertIsNone(team_idle(self.ports.files, status, st, NOW, self.land, held=frozenset({"eventlog"})))

    def test_patrolheld_unheld_order_remains_open_work(self):
        self.wo("one", zone="eventlog")
        self.wo("two", zone="other")
        out = team_idle(self.ports.files, {"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}}, NOW, self.land,
                        held=frozenset({"eventlog"}))
        self.assertTrue(out.startswith("TEAM IDLE WITH WORK:"))


class TeamIdleRecordTest(LandFolder, unittest.TestCase):
    """ZIT: team_idle's line through patrol.record, which decides what is new."""

    def test_open_work_changing_within_an_episode_is_not_new(self):
        self.wo("one")
        self.wo("two")
        st = {"Orc": {"state_since": HOUR_AGO}}
        rec = Path("/patrol.json")
        self.assertEqual(len(record(self.ports.files, self.ports.clock, rec, [self.line({"Orc": "idle"}, st)], NOW)), 1)
        self.ports.files.remove((self.land / "wo" / "two.json"))
        self.wo("fix-recheck-1")
        self.wo("fix-recheck-2")
        self.assertEqual(record(self.ports.files, self.ports.clock, rec, [team_idle(self.ports.files, {"Orc": "idle"}, st, NOW + 1800, self.land)], NOW + 1800), [])
