# codechi:test rit
"""Patrol sees a v5 work order that has stopped, and wakes the orchestrator for it (Bob, 2026-11-09)."""
import json
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.patrol.stalled_work_orders import stalled_work_orders
from dan.policy.landing_work_orders import landing_work_orders
from dan.scheduler import runtime_patrol
from dan.testing.patrol import patrol_inputs
from dan.testing.patrol_records import work_tree

from loop_support import make_runtime


class StalledTest(unittest.TestCase):
    def setUp(self):
        self.w = Path("/team")
        self.land = self.w / "land"
        self.ports = patrol_inputs(self.land / "wo")
        self.now = self.ports.clock.now()

    def tree(self, name, zone="eventlog", commits=1, age_min=120, queued=False, dirty=False, held=False):
        tr = self.w / "wo" / zone / name
        base = work_tree(self.ports, tr, int(self.now - age_min * 60), commits)
        if dirty:
            self.ports.git.working(str(tr)).files["edit.txt"] = b"x"
        rec = {"wo": name, "zone": zone, "tree": str(tr), "base": base}
        if queued:
            rec["queued"] = "2026-11-09T07:00:00-06:00"
        if held:
            rec["held"] = {"because": "R-340 item 2", "at": "2026-11-12T01:20:00-06:00"}
        self.ports.files.write_text(self.land / "wo" / f"{name}.json", json.dumps(rec))

    def lines(self, status=None, st=None, pending=None, landing=frozenset()):
        return stalled_work_orders(self.ports, self.land, status or {}, st or {}, pending or {}, self.now, landing=landing)

    def test_work_untouched_with_coordinator_asleep_is_flagged(self):
        self.tree("rework")
        out = self.lines()
        self.assertEqual(len(out), 1)
        self.assertIn("eventlog: STALLED WORK ORDER rework", out[0])
        self.assertIn("asleep", out[0])

    def test_a_commit_with_uncommitted_edits_counts(self):
        self.tree("edits", commits=1, dirty=True)
        self.assertEqual(len(self.lines()), 1)

    def test_not_flagged(self):
        self.tree("empty", commits=0)                       # held on purpose, or a cancelled start
        self.tree("fresh", zone="a", age_min=10)            # changed ten minutes ago
        self.tree("queued", zone="b", queued=True)          # waiting to land
        self.tree("busy", zone="c")                         # its coordinator is working
        self.tree("mail", zone="d")                         # mail is waiting for its coordinator
        self.tree("ruled", zone="e", held=True)             # held on purpose by a ruling (moot #3921)
        self.assertEqual(self.lines(status={"c": "working"}, pending={"d": 1}), [])

    def test_idle_coordinator_counts_after_twenty_minutes(self):
        self.tree("rework")
        self.assertEqual(self.lines(status={"eventlog": "idle"}, st={"eventlog": {"state_since": self.now - 300}}), [])
        self.assertEqual(len(self.lines(status={"eventlog": "idle"}, st={"eventlog": {"state_since": self.now - 3600}})), 1)

    def bounce(self, name, minutes_ago):
        p = self.land / "wo" / f"{name}.bounce.txt"
        self.ports.clock.wall_ns = int((self.now - minutes_ago * 60) * 1e9)
        self.ports.files.write_text(p, "AGENTS.md\n")

    def test_bounced_work_order_is_stalled(self):
        self.tree("conflicted", age_min=120)
        self.bounce("conflicted", 60)
        out = self.lines()
        self.assertEqual(len(out), 1)
        self.assertTrue(out[0].startswith("eventlog: STALLED WORK ORDER conflicted,"))

    def test_line_is_the_same_each_time(self):
        self.tree("rework")
        a = self.lines()
        self.now += 1800
        self.assertEqual(a, self.lines())

    def test_stopped_work_wakes_the_orchestrator_and_the_rest_rides_along(self):
        sent = []
        rt = make_runtime(SimpleNamespace())
        rt.team = SimpleNamespace(patrol_min=30, mirror_min=60, dir=self.w, product="forge",
                                  data=SimpleNamespace(manifest={}, orc_name=lambda: "Orc-Forge"))
        rt.store = SimpleNamespace(add=lambda *a, **k: sent.append((a[5], k.get("ride", False))))
        rt.log = lambda *a: None
        rt.herdr = SimpleNamespace(notify=lambda *a: None)
        lines = ["eventlog: STALLED WORK ORDER rework, ...", "BRANCHES: 1 here"]
        with patch.object(runtime_patrol, "findings", return_value=lines), \
                patch.object(runtime_patrol, "record", return_value=lines):
            rt.patrol({}, {}, self.now)
        self.assertEqual(len(sent), 2)
        woke = [t for t, ride in sent if not ride]
        self.assertEqual(len(woke), 1)
        self.assertIn("STALLED WORK ORDER", woke[0])
        self.assertTrue(any(ride and "BRANCHES" in t for t, ride in sent))


@pytest.mark.parametrize("landing, expected", [
    ({"landing", "other"}, []),
    ({"other"}, ["eventlog: STALLED WORK ORDER landing"]),
    (None, []),
])
def test_stalled_work_orders_landing(landing, expected):
    ports = patrol_inputs("/team/land/wo")
    tree = Path("/team/wo/eventlog/landing")
    base = work_tree(ports, tree, int(ports.clock.now() - 7200), 1)
    ports.files.write_text(Path("/team/land/wo/landing.json"), json.dumps({
        "wo": "landing", "zone": "eventlog", "tree": str(tree), "base": base}))
    lines = stalled_work_orders(ports, Path("/team/land"), {}, {}, {}, ports.clock.now(), landing=landing)
    assert [line.split(",", 1)[0] for line in lines] == expected


class StalledRangeUnitTest(unittest.TestCase):
    def patrol_record(self, extra, counts):
        land, tree = Path("/land"), Path("/tree")
        ports = patrol_inputs(land / "wo")
        base = work_tree(ports, tree, 990000)
        for rev, count in counts.items():
            ports.git.create_branch(str(tree), rev.removesuffix("..HEAD"), base if int(count) else "HEAD")
        rec = {"wo": "rework", "zone": "eventlog", "tree": str(tree), "base": "base-commit", **extra}
        ports.files.write_text(land / "wo/rework.json", json.dumps(rec))
        with patch.object(ports.git, "count_since", wraps=ports.git.count_since) as query:
            lines = stalled_work_orders(ports, land, {}, {}, {}, 1000000)
        return lines, query.call_args_list

    def test_v55_range_contract_unjoined_commits_are_stalled(self):
        lines, _ = self.patrol_record(
            {"v55": True, "bookmark": "zone/custom"},
            {"zone/custom..HEAD": "1", "base-commit..HEAD": "0"},
        )
        self.assertEqual(len(lines), 1)
        self.assertIn("eventlog: STALLED WORK ORDER rework", lines[0])

    def test_v55_range_contract_legacy_own_commit_is_stalled(self):
        lines, calls = self.patrol_record({}, {"base-commit..HEAD": "1"})
        self.assertEqual(len(lines), 1)
        self.assertIn("eventlog: STALLED WORK ORDER rework", lines[0])
        self.assertEqual(calls[0].args, ("/tree", "base-commit"))


MOOT = "/home/someone/devlop/codeteam/teams/moot.toml"
PY = "/opt/homebrew/Cellar/python@3.15/3.15.0_1/Frameworks/Python.framework/Versions/3.15/Resources/Python.app/Contents/MacOS/Python"
LAND = "/home/someone/devlop/codeteam/bin/codeteam-land"


class PatrolHeldStalledTest(unittest.TestCase):
    def test_patrolheld_work_order_is_not_stalled(self):
        land, tree = Path("/land"), Path("/tree")
        ports = patrol_inputs(land / "wo")
        base = work_tree(ports, tree, 1000000)
        ports.files.write_text(land / "wo/rework.json", json.dumps({
            "wo": "rework", "zone": "eventlog", "tree": str(tree), "base": base}))
        lines = stalled_work_orders(ports, land, {}, {}, {}, 2_000_000_000.0)
        self.assertEqual(len(lines), 1)
        self.assertIn("eventlog: STALLED WORK ORDER rework", lines[0])
        self.assertEqual(stalled_work_orders(ports, land, {}, {}, {}, 2_000_000_000.0,
                                             held=frozenset({"eventlog"})), [])


@pytest.mark.parametrize("listing, expected", [
    pytest.param(f"{PY} {LAND} {MOOT} land agent-a1\n", {"agent-a1"}, id="python"),
    pytest.param(f"{PY} {LAND} {MOOT} land agent-a1 --with agent-a2 --with=agent-a3 --fixes agent-a9#1\n",
                 {"agent-a1", "agent-a2", "agent-a3", "agent-a9#1"}, id="set"),
    pytest.param(f"{LAND} {MOOT} land agent-a1\n", {"agent-a1"}, id="direct"),
    pytest.param("", set(), id="empty"),
])
def test_landing_work_order_names(listing, expected):
    assert landing_work_orders(listing, MOOT) == expected


class LandingWorkOrdersTest(unittest.TestCase):
    """Which work orders a live `codeteam-land <manifest> land` names, read from a process listing (Orc-Moot #4070)."""

    def names(self, *lines, manifest=MOOT):
        return landing_work_orders("\n".join(lines) + "\n", manifest)

    def test_another_team_another_command_or_no_land_names_nothing(self):
        self.assertEqual(self.names(f"{PY} {LAND} /home/someone/devlop/codeteam/teams/tessera.toml land agent-a1"), set())
        self.assertEqual(self.names(f"{PY} {LAND} {MOOT} queue-run", f"{PY} {LAND} {MOOT} land-hold agent-a1"), set())
        self.assertEqual(self.names(f"{PY} /home/someone/devlop/codeteam/bin/zone-tool job submit --key agent-a1"), set())

    def test_a_command_line_that_only_mentions_a_land_names_nothing(self):
        # A shell wrapper or a session whose prompt quotes the command is not the land itself.
        self.assertEqual(self.names(f"/bin/zsh -c source x.sh && {LAND} {MOOT} land agent-a1",
                                    f"/home/someone/.local/bin/claude --agent zone-coordinator run {LAND} {MOOT} land agent-a2"),
                         set())
