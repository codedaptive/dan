"""TEAM IDLE WITH WORK: patrol's line for a whole team stopped with open work, which wakes the orchestrator and tells
Bob once per episode (Bob, Q-stall-alarm (a), Orc-Mortar #4448, D516).

ZUTs (the unit group): TeamIdleTest and PatrolHeldTeamIdleTest run team_idle alone, over landing records in a temp
folder and sessions that are plain dicts.
ZIT (integration_only, the integration group; codeteam-jj Nagatha via #4510, D522): TeamIdleRecordTest joins
team_idle with patrol.record's dedup.
How patrol carries the line (Runtime.patrol, patrol.findings) is in test_team_idle_patrol.py; land records that are not
JSON objects, in test_team_idle_records.py."""
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2.team_idle import team_idle  # noqa: E402
from conftest import integration_only  # noqa: E402

NOW = 2_000_000_000.0
HOUR_AGO = NOW - 3700


class LandFolder:
    """A land folder in a temp directory with work order records and queue entries, for team_idle."""

    def setUp(self):
        self.land = Path(tempfile.mkdtemp()) / "land"
        (self.land / "wo").mkdir(parents=True)
        (self.land / "queue").mkdir()

    def wo(self, name, **rec):
        (self.land / "wo" / f"{name}.json").write_text(json.dumps({"wo": name, "zone": "eventlog", **rec}))

    def entry(self, name, hold):
        (self.land / "queue" / f"{name}.json").write_text(json.dumps({"wo": name, "hold": hold}))

    def line(self, status, st):
        return team_idle(status, st, NOW, self.land)


@pytest.mark.parametrize("status, state", [
    pytest.param({"Orc": "idle", "eventlog": "working"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": HOUR_AGO}}, id="working"),
    pytest.param({"Orc": "idle", "eventlog": "blocked"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": HOUR_AGO}}, id="blocked"),
    pytest.param({"Orc": "idle", "eventlog": "idle"},
                 {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": NOW - 1800}}, id="recent_work"),
    pytest.param({}, {}, id="no_sessions"),
    pytest.param({"Orc": "idle"}, {}, id="no_times"),
])
def test_team_idle_without_idle_work(tmp_path, status, state):
    land = tmp_path / "land"
    (land / "wo").mkdir(parents=True)
    (land / "queue").mkdir()
    (land / "wo" / "rework.json").write_text(json.dumps({"wo": "rework", "zone": "eventlog"}))
    assert team_idle(status, state, NOW, land) is None


class TeamIdleTest(LandFolder, unittest.TestCase):
    def test_a_team_idle_an_hour_with_an_open_work_order_is_reported(self):
        self.wo("rework")
        out = self.line({"Orc": "idle", "eventlog": "absent"},
                        {"Orc": {"state_since": HOUR_AGO}, "eventlog": {"state_since": NOW - 7200}})
        self.assertTrue(out.startswith("TEAM IDLE WITH WORK: no session of this team has worked since "))
        self.assertIn(time.strftime("%m-%d %H:%M", time.localtime(HOUR_AGO)), out)
        self.assertIn("while a work order is open or a queued landing is held", out)
        self.assertTrue(any(w in out for w in patrol.WAKES))

    def test_worked_at_comes_before_state_since(self):
        # A session put to sleep at 10 min ago had last worked 70 min ago: the team is idle since then.
        self.wo("rework")
        out = self.line({"Orc": "absent"}, {"Orc": {"state_since": NOW - 600, "worked_at": NOW - 4200}})
        self.assertIn(time.strftime("%m-%d %H:%M", time.localtime(NOW - 4200)), out)
        self.assertIsNone(self.line({"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200, "worked_at": NOW - 600}}))

    def test_no_open_work_is_not_reported(self):
        self.wo("waiting", queued="2026-11-15T10:00:00-06:00")      # the runner's, not a session's
        self.wo("docs-stamp")                                       # the landing tool's own
        (self.land / "wo" / "old.landed.json").write_text(json.dumps({"wo": "old"}))
        (self.land / "wo" / "gone.retired.json").write_text(json.dumps({"wo": "gone"}))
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
        self.assertEqual(team_idle({"Orc": "idle"}, st, NOW + 5 * 3600, self.land), first)

    def test_open_work_changing_within_an_episode_leaves_the_line_unchanged(self):
        # D520: patrol.record compares whole lines, so the line must not change when a held landing is released or a
        # work order is cut while nobody works.
        self.wo("one")
        self.wo("two")
        self.entry("squash", hold=True)
        st = {"Orc": {"state_since": HOUR_AGO}}
        first = self.line({"Orc": "idle"}, st)
        (self.land / "wo" / "two.json").unlink()
        self.entry("squash", hold=False)
        self.wo("fix-recheck-1")
        self.wo("fix-recheck-2")
        self.assertEqual(team_idle({"Orc": "idle"}, st, NOW + 1800, self.land), first)

class PatrolHeldTeamIdleTest(LandFolder, unittest.TestCase):
    def test_patrolheld_only_held_order_is_not_open_work(self):
        self.wo("rework")
        status, st = {"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}}
        self.assertIsNotNone(team_idle(status, st, NOW, self.land))
        self.assertIsNone(team_idle(status, st, NOW, self.land, held=frozenset({"eventlog"})))

    def test_patrolheld_unheld_order_remains_open_work(self):
        self.wo("one", zone="eventlog")
        self.wo("two", zone="other")
        out = team_idle({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}}, NOW, self.land,
                        held=frozenset({"eventlog"}))
        self.assertTrue(out.startswith("TEAM IDLE WITH WORK:"))

    def test_patrolheld_landing_hold_remains_open_work(self):
        self.wo("squash", queued="2026-11-15T04:39:00-06:00")
        self.entry("squash", hold=True)
        out = team_idle({"Orc": "idle"}, {"Orc": {"state_since": HOUR_AGO}}, NOW, self.land,
                        held=frozenset({"eventlog"}))
        self.assertTrue(out.startswith("TEAM IDLE WITH WORK:"))


@integration_only
class TeamIdleRecordTest(LandFolder, unittest.TestCase):
    """ZIT: team_idle's line through patrol.record, which decides what is new."""

    def test_open_work_changing_within_an_episode_is_not_new(self):
        # Kong (Orc-Codeteam-jj #4500, D520): a held landing released or a work order cut while nobody works must not
        # make the line new, or the orchestrator is woken and Bob told a second time in one episode.
        self.wo("one")
        self.wo("two")
        self.entry("squash", hold=True)
        st = {"Orc": {"state_since": HOUR_AGO}}
        rec = Path(tempfile.mkdtemp()) / "patrol.json"
        self.assertEqual(len(patrol.record(rec, [self.line({"Orc": "idle"}, st)], NOW)), 1)
        (self.land / "wo" / "two.json").unlink()
        self.entry("squash", hold=False)
        self.wo("fix-recheck-1")
        self.wo("fix-recheck-2")
        self.assertEqual(patrol.record(rec, [team_idle({"Orc": "idle"}, st, NOW + 1800, self.land)], NOW + 1800), [])


if __name__ == "__main__":
    unittest.main()
