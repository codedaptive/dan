"""Integration: patrol.findings carries queue_refusals' line, asked for the team's land folder at the patrol's time, and
that line wakes the orchestrator. The patrol's lane_work, branch_leftovers, running_lands, waiting_reviews,
stalled_work_orders and team_idle are faked; lane_lines and patrol_squash_held run unpatched and find nothing for this
team, and patrol.findings probes the real filesystem at /nonexistent-root/land, which does not exist."""
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from codeteam2 import patrol  # noqa: E402

pytestmark = pytest.mark.skipif(
    os.environ.get("CODETEAM_TEST_GROUP", "unit") != "integration",
    reason="integration group only; run with CODETEAM_TEST_GROUP=integration",
)

NOW = 2_000_000_000.0


class PatrolCarriesRefusalTest(unittest.TestCase):
    def setUp(self):
        root = Path("/nonexistent-root")
        self.team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                                    manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                                    held=lambda k: False)
        self.store = SimpleNamespace(pending=lambda held=True: [])
        for target, result in (("codeteam2.team.v1.lane_work", ([], [], [], 0, [])),
                               ("codeteam2.team.v1.branch_leftovers", ([], [], [], 0, 0, 0)),
                               ("codeteam2.patrol.running_lands", set()),
                               ("codeteam2.patrol.waiting_reviews", []),
                               ("codeteam2.patrol.stalled_work_orders", []),
                               ("codeteam2.patrol.team_idle", None)):
            p = patch(target, return_value=result)
            p.start()
            self.addCleanup(p.stop)

    def test_findings_carry_the_refusal_and_it_wakes(self):
        with patch("codeteam2.patrol.queue_refusals", return_value=["LANDING REFUSED: x"]) as refusals:
            lines = patrol.findings(self.team, {"alpha": "working"}, {}, self.store, NOW)
        self.assertIn("LANDING REFUSED: x", lines)
        self.assertEqual(refusals.call_args.args, (Path("/nonexistent-root/land"), 2_000_000_000.0))
        self.assertIn("LANDING REFUSED", patrol.WAKES)


if __name__ == "__main__":
    unittest.main()
