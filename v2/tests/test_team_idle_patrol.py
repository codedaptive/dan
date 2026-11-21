"""TEAM IDLE WITH WORK through patrol: Runtime.patrol wakes the orchestrator and tells Bob, and patrol.findings adds
team_idle's line (Bob, Q-stall-alarm (a), Orc-Mortar #4448, D516). team_idle's own tests are in test_team_idle.py.

ZUTs (the unit group): PatrolUnitTest runs Runtime.patrol with patrol.findings and patrol.record faked;
FindingsUnitTest and PatrolHeldFindingsTest run patrol.findings with its collaborators faked.
ZITs (integration_only, the integration group; codeteam-jj Nagatha via #4510, D522): PatrolTellsBobTest joins
Runtime.patrol with the real patrol.record, and FindingsTest joins patrol.findings with the real team_idle."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol, scheduler  # noqa: E402
from conftest import integration_only  # noqa: E402

NOW = 2_000_000_000.0


def run_patrol(lines, fake_record):
    """Runtime.patrol over the given findings, with its store and herdr as stand-ins; fake_record: patrol.record is
    replaced by one that calls every line new. Returns (the store's (text, ride) adds, herdr's notifications)."""
    from unittest.mock import patch
    sent, told = [], []
    rt = object.__new__(scheduler.Runtime)
    rt.team = SimpleNamespace(patrol_min=30, dir=Path(tempfile.mkdtemp()), product="mortar",
                              t=SimpleNamespace(orc_name=lambda: "Orc-Mortar"))
    rt.store = SimpleNamespace(add=lambda *a, **k: sent.append((a[5], k.get("ride", False))))
    rt.log = lambda *a: None
    rt.herdr = SimpleNamespace(notify=lambda *a: told.append(a))
    with patch.object(scheduler.runtime_patrol.patrol_mod, "findings", lambda *a: lines):
        if fake_record:
            with patch.object(scheduler.runtime_patrol.patrol_mod, "record", lambda path, found, now=None: list(found)):
                rt.patrol({}, {}, NOW)
        else:
            rt.patrol({}, {}, NOW)
    return sent, told


TEAM_LINE = "TEAM IDLE WITH WORK: no session of this team has worked since 11-15 04:43 (over 60 min) while ..."
LANE_LINE = "eventlog: IDLE WITH WORK, idle 40 min, 1 queued (r1)"


class PatrolUnitTest(unittest.TestCase):
    """ZUT: Runtime.patrol alone; what is new comes from a fake patrol.record."""

    def test_team_idle_wakes_the_orchestrator_and_tells_bob(self):
        sent, told = run_patrol([TEAM_LINE], fake_record=True)
        self.assertEqual([ride for t, ride in sent if TEAM_LINE in t], [False])
        self.assertEqual(told, [("codeteam mortar: the team is idle with open work", TEAM_LINE)])

    def test_a_lane_idle_with_work_tells_only_the_orchestrator(self):
        sent, told = run_patrol([LANE_LINE], fake_record=True)
        self.assertEqual(len(sent), 1)
        self.assertEqual(told, [])


@integration_only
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
        root = Path(tempfile.mkdtemp())
        (root / "land" / "wo").mkdir(parents=True)
        (root / "land" / "wo" / "rework.json").write_text(json.dumps({"wo": "rework", "zone": "eventlog"}))
        tdir = root / "team-v2"
        tdir.mkdir()
        if down:
            (tdir / "down").write_text("")
        v1t = SimpleNamespace(root=root, manifest="m.toml", lab=False)
        return SimpleNamespace(t=v1t, team_json=lambda: {"lanes": lanes or {}}, dir=tdir, manifest="m.toml",
                               halted=lambda: halted, held=lambda k: False)

    def findings(self, team):
        store = SimpleNamespace(pending=lambda held=True: [])
        from unittest.mock import patch
        with patch.object(patrol, "running_lands", lambda m: set()), \
                patch("codeteam2.team.v1.branch_leftovers", lambda t, tj: ([], [], [])):
            return patrol.findings(team, {"Orc": "idle"}, {"Orc": {"state_since": NOW - 7200}}, store, NOW)


class FindingsUnitTest(FindingsTeam, unittest.TestCase):
    """ZUT: patrol.findings with team_idle faked: it asks team_idle about the team's land folder and adds its line,
    and never asks for a halted or ending team."""

    def findings_with(self, team):
        from unittest.mock import patch
        asked = []

        def fake(status, st, now, land, held=frozenset()):
            asked.append((land, held))
            return "TEAM IDLE WITH WORK: fake"
        with patch.object(patrol, "team_idle", fake):
            return self.findings(team), asked

    def test_an_idle_v5_team_gets_the_line(self):
        team = self.team()
        lines, asked = self.findings_with(team)
        self.assertIn("TEAM IDLE WITH WORK: fake", lines)
        self.assertEqual(asked, [(team.t.root / "land", frozenset())])

    def test_a_halted_or_ending_team_does_not(self):
        for team in (self.team(halted=True), self.team(down=True)):
            lines, asked = self.findings_with(team)
            self.assertNotIn("TEAM IDLE WITH WORK: fake", lines)
            self.assertEqual(asked, [])


class PatrolHeldFindingsTest(unittest.TestCase):
    def setUp(self):
        from unittest.mock import patch
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        (root / "land" / "wo").mkdir(parents=True)
        self.held = {"alpha"}
        self.team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                                    manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                                    held=lambda k: k in self.held)
        self.store = SimpleNamespace(pending=lambda held=True: [])
        self.work = ([['r', 'x', '-']], [], [], 0, ['r1'])
        self.lane = patch("codeteam2.team.v1.lane_work", side_effect=lambda *a: self.work)
        self.lane.start()
        self.addCleanup(self.lane.stop)
        for target, result in (("codeteam2.team.v1.branch_leftovers", ([], [], [], 0, 0, 0)),
                               ("codeteam2.patrol.running_lands", set()),
                               ("codeteam2.patrol.waiting_reviews", []),
                               ("codeteam2.patrol.stalled_work_orders", []),
                               ("codeteam2.patrol.team_idle", None)):
            p = patch(target, return_value=result)
            p.start()
            self.addCleanup(p.stop)

    def lines(self, status):
        return patrol.findings(self.team, status, {"alpha": {"state_since": NOW - 7200}}, self.store, NOW)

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
        self.work = ([['r', 'x', '-']], [], ['r1'], 2, [])
        self.held.clear()
        lines = self.lines({"alpha": "idle"})
        self.assertTrue(any("alpha: DEAD LEAD" in line for line in lines))
        self.assertTrue(any("alpha: 2 ledger row(s) past queued" in line for line in lines))
        self.held.add("alpha")
        lines = self.lines({"alpha": "idle"})
        self.assertFalse(any("alpha: DEAD LEAD" in line or "past queued" in line for line in lines))

    def test_patrolheld_lane_has_no_serial_line(self):
        self.work = ([['r', 'x', '-']], [], [], 0, ['r1', 'r2'])
        self.held.clear()
        self.assertTrue(any("alpha: SERIAL" in line for line in self.lines({"alpha": "working"})))
        self.held.add("alpha")
        self.assertFalse(any("alpha: SERIAL" in line for line in self.lines({"alpha": "working"})))

    def test_patrolheld_removing_hold_restores_line_next_round(self):
        first = self.lines({})
        self.held.clear()
        second = self.lines({})
        self.assertFalse(any("alpha: ASLEEP WITH WORK" in line for line in first))
        self.assertTrue(any("alpha: ASLEEP WITH WORK" in line for line in second))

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


@integration_only
class FindingsTest(FindingsTeam, unittest.TestCase):
    """ZIT: patrol.findings with the real team_idle adds the line for a v5 team, and never for a halted or ending one."""

    def test_an_idle_v5_team_gets_the_line(self):
        self.assertTrue(any(x.startswith("TEAM IDLE WITH WORK") for x in self.findings(self.team())))


if __name__ == "__main__":
    unittest.main()
