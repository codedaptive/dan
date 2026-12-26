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
    """An in-memory land folder with work order records and queue entries, for team_idle."""

    def setUp(self):
        self.ports = patrol_inputs()
        self.land = Path("/land")
        self.ports.files.ensure_folder((self.land / "wo"))
        self.ports.files.ensure_folder((self.land / "queue"))

    def wo(self, name, **rec):
        self.ports.files.write_text((self.land / "wo" / f"{name}.json"), json.dumps({"wo": name, "zone": "eventlog", **rec}))

    def entry(self, name, hold):
        self.ports.files.write_text((self.land / "queue" / f"{name}.json"), json.dumps({"wo": name, "hold": hold}))

    def line(self, status, st):
        return team_idle(self.ports.files, status, st, NOW, self.land)


@pytest.mark.parametrize("status, state, record, covered, expected", [
    pytest.param({"Orc": "idle", "eventlog": "working"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": HOUR_AGO}}, {}, None, None, id="working"),
    pytest.param({"Orc": "idle", "eventlog": "blocked"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": HOUR_AGO}}, {}, None, None, id="blocked"),
    pytest.param({"Orc": "idle", "eventlog": "idle"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": NOW - 1800}}, {}, None, None, id="recent_work"),
    pytest.param({}, {}, {}, None, None, id="no_sessions"),
    pytest.param({"Orc": "idle"}, {}, {}, None, None, id="no_times"),
    pytest.param({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}},
                 {"held": {"because": "waiting for a ruling", "at": "2026-11-15T10:00:00-06:00"}}, None, None, id="wo_held"),
    pytest.param({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}}, {},
                 lambda rec: rec["wo"] == "rework", None, id="covered"),
    pytest.param({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}}, {},
                 lambda rec: rec["wo"] != "rework", "TEAM IDLE WITH WORK:", id="not-covered"),
])
def test_team_idle_without_idle_work(tmp_path, status, state, record, covered, expected):
    ports = patrol_inputs(tmp_path)
    land = tmp_path / "land"
    ports.files.ensure_folder((land / "wo"))
    ports.files.ensure_folder((land / "queue"))
    ports.files.write_text((land / "wo" / "rework.json"), json.dumps({"wo": "rework", "zone": "eventlog", **record}))
    line = team_idle(ports.files, status, state, NOW, land, covered=covered)
    if expected is None:
        assert line is None
    else:
        assert line is not None and line.startswith(expected)


@pytest.mark.parametrize("director_state, director_worked", [
    pytest.param("working", HOUR_AGO, id="timed-working"),
    pytest.param("idle", NOW - 300, id="timed-recent-work"),
])
def test_timed_wake_excluded(director_state, director_worked):
    land = LandFolder()
    land.setUp()
    land.wo("rework")
    status = {"Orc": "idle", "Director": director_state}
    state = {"Orc": {"worked_at": HOUR_AGO}, "Director": {"worked_at": director_worked}}
    line = team_idle(land.ports.files, status, state, NOW, land.land, timed=frozenset({"Director"}))
    assert line is not None
    assert line.startswith("TEAM IDLE WITH WORK:")
    assert time.strftime("%m-%d %H:%M", time.localtime(1_999_996_300)) in line


class TeamIdleTest(LandFolder, unittest.TestCase):
    def test_a_team_idle_an_hour_with_an_open_work_order_is_reported(self):
        self.wo("rework")
        out = self.line({"Orc": "idle", "eventlog": "absent"},
                        {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": NOW - 7200}})
        self.assertTrue(out.startswith("TEAM IDLE WITH WORK: no session of this team has worked since "))
        self.assertIn(time.strftime("%m-%d %H:%M", time.localtime(HOUR_AGO)), out)
        self.assertIn("while a work order is open or a queued landing is held", out)
        self.assertTrue(any(w in out for w in WAKES))

    def test_worked_at_comes_before_state_since(self):
        # A session put to sleep at 10 min ago had last worked 70 min ago: the team is idle since then.
        self.wo("rework")
        out = self.line({"Orc": "absent"}, {"Orc": {"state_since": NOW - 600, "worked_at": NOW - 4200}})
        self.assertIn(time.strftime("%m-%d %H:%M", time.localtime(NOW - 4200)), out)
        self.assertIsNone(self.line({"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200, "worked_at": NOW - 600}}))

    def test_no_open_work_is_not_reported(self):
        self.wo("waiting", queued="2026-11-15T10:00:00-06:00")      # the runner's, not a session's
        self.wo("docs-stamp")                                       # the landing tool's own
        self.ports.files.write_text((self.land / "wo" / "old.landed.json"), json.dumps({"wo": "old"}))
        self.ports.files.write_text((self.land / "wo" / "gone.retired.json"), json.dumps({"wo": "gone"}))
        self.entry("waiting", hold=False)
        self.assertIsNone(self.line({"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200}}))

    def test_a_held_landing_is_open_work(self):
        self.wo("squash", queued="2026-11-15T04:39:00-06:00")
        self.entry("squash", hold=True)
        self.assertIsNotNone(self.line({"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200}}))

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

    def test_patrolheld_landing_hold_remains_open_work(self):
        self.wo("squash", queued="2026-11-15T04:39:00-06:00")
        self.entry("squash", hold=True)
        out = team_idle(self.ports.files, {"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}}, NOW, self.land,
                        held=frozenset({"eventlog"}))
        self.assertTrue(out.startswith("TEAM IDLE WITH WORK:"))


class TeamIdleRecordTest(LandFolder, unittest.TestCase):
    """ZIT: team_idle's line through patrol.record, which decides what is new."""

    def test_open_work_changing_within_an_episode_is_not_new(self):
        # Kong (Orc-Codeteam-jj #4500, D520): a held landing released or a work order cut while nobody works must not
        # make the line new, or the orchestrator is woken and Bob told a second time in one episode.
        self.wo("one")
        self.wo("two")
        self.entry("squash", hold=True)
        st = {"Orc": {"state_since": HOUR_AGO}}
        rec = Path("/patrol.json")
        self.assertEqual(len(record(self.ports.files, self.ports.clock, rec, [self.line({"Orc": "idle"}, st)], NOW)), 1)
        self.ports.files.remove((self.land / "wo" / "two.json"))
        self.entry("squash", hold=False)
        self.wo("fix-recheck-1")
        self.wo("fix-recheck-2")
        self.assertEqual(record(self.ports.files, self.ports.clock, rec, [team_idle(self.ports.files, {"Orc": "idle"}, st, NOW + 1800, self.land)], NOW + 1800), [])
