# codechi:test rit
"""Patrol delivers idle findings once and suppresses work deliberately held or stopped."""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace

import pytest

from dan.patrol import findings as patrol
from dan.scheduler import runtime_patrol
from dan.testing.patrol import patrol_inputs

from loop_support import make_runtime

NOW = 2_000_000_000.0


def run_patrol(lines, fake_record):
    """Runtime.patrol over the given findings, with its store and herdr as stand-ins; fake_record: patrol.record is
    replaced by one that calls every line new. Returns (the store's (text, ride) adds, herdr's notifications)."""
    from unittest.mock import patch

    team = SimpleNamespace(patrol_min=30, dir=Path("/team"), product="mortar", manifest="/team/m.toml",
                           data=SimpleNamespace(root=Path("/team"), manifest={"seats": {"orchestrator": "Orc-Mortar"}}))
    rt = make_runtime(team, log=lambda *_: None)
    with patch.object(runtime_patrol, "findings", lambda *a: lines):
        if fake_record:
            with patch.object(runtime_patrol, "record", lambda files, clock, path, found, now=None: list(found)):
                rt.patrol({}, {}, NOW)
        else:
            rt.patrol({}, {}, NOW)
    return [(row["body"], bool(row["ride"])) for row in rt.store.pending()], rt.herdr.notifications


LANE_LINE = "eventlog: IDLE WITH WORK, idle 40 min, 1 queued (r1)"


class PatrolUnitTest(unittest.TestCase):
    """ZUT: Runtime.patrol alone; what is new comes from a fake patrol.record."""

    def test_a_lane_idle_with_work_tells_only_the_orchestrator(self):
        sent, told = run_patrol([LANE_LINE], fake_record=True)
        self.assertEqual(len(sent), 1)
        self.assertEqual(told, [])

    def test_a_dead_lead_tells_bob(self):
        line = "alpha: DEAD LEAD on r1: helper a1 (lead) last wrote at 00:00 (interrupt)"
        _, told = run_patrol([line], fake_record=True)
        self.assertEqual(told, [("codeteam mortar: a request lead died", line)])


class PatrolTellsBobTest(unittest.TestCase):
    """ZIT: Runtime.patrol with the real patrol.record."""

    def run_patrol(self, lines):
        return run_patrol(lines, fake_record=False)

    def test_team_idle_wakes_the_orchestrator_and_tells_bob(self):
        line = "TEAM IDLE WITH WORK: no session of this team has worked since 11-15 04:43 (over 60 min) while ..."
        sent, told = self.run_patrol([line])
        self.assertEqual([(t, ride) for t, ride in sent if line in t], [(sent[0][0], False)])
        self.assertEqual(told, [("codeteam mortar: the team is idle with open work", line)])


class FindingsTeam:
    """A v5 team for patrol.findings: a land folder with one open work order, and a halted or ending marker."""

    def team(self, halted=False, down=False, lanes=None):
        root = Path("/team")
        self.ports = patrol_inputs(root)
        self.ports.files.ensure_folder((root / "land" / "wo"))
        self.ports.files.write_text((root / "land" / "wo" / "rework.json"), json.dumps({"wo": "rework", "zone": "eventlog"}))
        tdir = root / "team-v2"
        self.ports.files.ensure_folder(tdir)
        if down:
            self.ports.files.write_text((tdir / "down"), "")
        v1t = SimpleNamespace(root=root, manifest="m.toml", lab=False)
        return SimpleNamespace(t=v1t, machine=self.ports, team_json=lambda: {"lanes": lanes or {}}, dir=tdir, manifest="m.toml",
                               halted=lambda: halted, held=lambda k: False)

    def findings(self, team):
        store = SimpleNamespace(pending=lambda held=True: [])
        return patrol.findings(team.machine, team, {"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200}}, store, NOW)


class FindingsUnitTest(FindingsTeam, unittest.TestCase):
    """ZUT: patrol.findings with team_idle faked: it never asks team_idle about a halted or ending team."""

    def findings_with(self, team):
        from unittest.mock import patch
        asked = []

        def fake(files, status, st, now, land, held=frozenset(), timed=frozenset()):
            asked.append((land, held))
            return "TEAM IDLE WITH WORK: fake"
        with patch.object(patrol, "team_idle", fake):
            return self.findings(team), asked

    def test_a_halted_or_ending_team_does_not(self):
        for team in (self.team(halted=True), self.team(down=True)):
            lines, asked = self.findings_with(team)
            self.assertNotIn("TEAM IDLE WITH WORK: fake", lines)
            self.assertEqual(asked, [])


class PatrolHeldFindingsTest(unittest.TestCase):
    def setUp(self):
        root = Path("/team")
        self.ports = patrol_inputs(root / "land/wo")
        self.held = {"alpha"}
        self.team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                                    manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                                    held=lambda k: k in self.held)
        self.store = SimpleNamespace(pending=lambda held=True: [])
        self.ports.ledger.rows["alpha"] = [["r1", "queued", "-"]]

    def lines(self, status):
        state = {"alpha": {"state_since": NOW - 7200, "transcript": "/team/session.jsonl"}}
        return patrol.findings(self.ports, self.team, status, state, self.store, NOW)

    def test_patrolheld_awake_lane_has_no_idle_with_work(self):
        self.held.clear()
        self.assertTrue(any("alpha: IDLE WITH WORK" in line for line in self.lines({"alpha": "idle"})))
        self.held.add("alpha")
        self.assertFalse(any("alpha: IDLE WITH WORK" in line for line in self.lines({"alpha": "idle"})))

    def test_patrolheld_absent_lane_has_no_asleep_with_work(self):
        self.held.clear()
        self.assertTrue(any("alpha: ASLEEP WITH WORK" in line for line in self.lines({})))
        self.held.add("alpha")
        self.assertFalse(any("alpha: ASLEEP WITH WORK" in line for line in self.lines({})))

    def test_patrolheld_lane_has_no_dead_lead_or_parked_rows(self):
        from unittest.mock import patch
        self.ports.ledger.rows["alpha"] = [["r1", "working", "agent-a1"], ["p1", "working", "-"], ["p2", "working", "-"]]
        self.ports.ledger.helpers["/team/session.jsonl", "a1"] = ("dead", "interrupt", "2033-05-18T03:33:19Z")
        self.held.clear()
        # DEAD LEAD needs a lead whose own records show it ended (SPEC-api-retry-wait-2026-12-02 §4.6).
        dead = {"state": "dead", "id": "a1", "description": "lead", "last_at": 0.0, "last_what": "interrupt"}
        with patch("dan.patrol.lane_lines.lead_state", return_value=dead):
            lines = self.lines({"alpha": "idle"})
        self.assertTrue(any("alpha: DEAD LEAD" in line for line in lines))
        self.assertTrue(any("alpha: 2 ledger row(s) past queued" in line for line in lines))
        self.held.add("alpha")
        lines = self.lines({"alpha": "idle"})
        self.assertFalse(any("alpha: DEAD LEAD" in line or "past queued" in line for line in lines))

    def test_patrolheld_lane_has_no_serial_line(self):
        self.ports.ledger.rows["alpha"].append(["r2", "queued", "-"])
        self.held.clear()
        self.assertTrue(any("alpha: SERIAL" in line for line in self.lines({"alpha": "working"})))
        self.held.add("alpha")
        self.assertFalse(any("alpha: SERIAL" in line for line in self.lines({"alpha": "working"})))

    def test_patrolheld_findings_passes_held_to_stalled_check(self):
        from unittest.mock import patch
        with patch.object(patrol, "stalled_work_orders", return_value=[]) as stalled:
            self.lines({})
        self.assertEqual(stalled.call_args.kwargs.get("held"), frozenset({"alpha"}))

    def test_patrolheld_findings_passes_held_to_team_idle(self):
        from unittest.mock import patch
        with patch.object(patrol, "team_idle", return_value=None) as idle:
            self.lines({})
        self.assertEqual(idle.call_args.kwargs.get("held"), frozenset({"alpha"}))


@pytest.mark.parametrize("assistants, status, state", [
    pytest.param({}, {"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200}}, id="idle-team"),
    pytest.param({"Director": {"name": "Director", "timed_wake_min": 30}},
                 {"Orc": "idle", "Director": "working"},
                 {"Orc": {"state_since": NOW - 7200}, "Director": {"state_since": NOW - 7200}},
                 id="timed-working-seat"),
])
def test_findings_team_idle(assistants, status, state):
    setup = FindingsTeam()
    team = setup.team()
    team.data = SimpleNamespace(assistants=assistants)
    store = SimpleNamespace(pending=lambda held=True: [])
    lines = patrol.findings(team.machine, team, status, state, store, NOW)
    assert any(line.startswith("TEAM IDLE WITH WORK:") for line in lines)
