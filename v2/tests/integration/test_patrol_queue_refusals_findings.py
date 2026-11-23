"""Integration: patrol.findings carries queue_refusals' line, asked for the team's land folder at the patrol's time, and
that line wakes the orchestrator. The patrol's lane_work, branch_leftovers, running_lands, waiting_reviews,
stalled_work_orders and team_idle are faked; lane_lines, unanswered_requests and patrol_squash_held run unpatched and
find nothing for this team (but for the absent-mail and not-taken-up tests' own lines), and patrol.findings probes the
real filesystem at /nonexistent-root/land, which does not exist. The absent-mail and not-taken-up tests use a real
SQLite message store and also fake queue_refusals. The not-taken-up test also fakes patrol_squash_held and its own
lane_work (epsilon has a ledger row), and probes a temp root with two work-order records and a real git repository
whose commits provide landing and publish evidence."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2.store import Store  # noqa: E402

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

    def test_findings_ignore_ride_and_broadcast_for_absent_mail(self):
        cases = (
            (False, []),
            (True, ["alpha: ABSENT WITH MAIL, waiting since 2026-11-09 12:20, not started"]),
        )
        for real_mail, expected in cases:
            with self.subTest(real_mail=real_mail), tempfile.TemporaryDirectory() as tmp:
                store = Store(Path(tmp) / "messages.db")
                with closing(store.db), patch("codeteam2.patrol.queue_refusals", return_value=[]):
                    ride = store.add("team", "sender", "NOTE", "alpha", "alpha", "ride", ride=True)
                    broadcast = store.add("team", "sender", "NOTE", "alpha", "alpha", "broadcast")
                    store.mark(broadcast, "queued", note="broadcast")
                    store.db.execute("UPDATE messages SET ts=? WHERE id=?", ("2026-11-09T12:00:00+00:00", ride))
                    store.db.execute("UPDATE messages SET ts=? WHERE id=?", ("2026-11-09T12:10:00+00:00", broadcast))
                    if real_mail:
                        mid = store.add("team", "sender", "NOTE", "alpha", "alpha", "real")
                        store.db.execute("UPDATE messages SET ts=? WHERE id=?", ("2026-11-09T12:20:00+00:00", mid))
                    lines = patrol.findings(self.team, {}, {}, store, NOW)
                    self.assertEqual([line for line in lines if "ABSENT WITH MAIL" in line], expected)

    def test_findings_unanswered_requests_skip_held_and_display_name_reply(self):
        lanes = ("alpha", "beta", "gamma", "delta", "epsilon", "zeta", "eta", "theta", "iota", "kappa")
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            subprocess.run(["git", "init", "-b", "main", str(root)], check=True, capture_output=True)
            for date, message in (("2033-05-18T02:00:00+00:00", "wo-a (alpha)\n\nWork-Order: wo-a\nZone: alpha"),
                                  ("2033-05-18T03:00:00+00:00", "wo-i (iota)\n\nWork-Order: wo-i\nZone: iota"),
                                  ("2033-05-18T03:10:00+00:00", "land kqzvxyop (zone/kappa)")):
                subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit",
                                "--allow-empty", "-m", message], cwd=root, check=True, capture_output=True,
                               env={**os.environ, "GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date})
            wo_dir = root / "land" / "wo"
            wo_dir.mkdir(parents=True)
            tree = root / "existing-tree"
            tree.mkdir()
            for wo, lane, path in (("wo-live", "zeta", tree), ("wo-missing", "eta", root / "missing-tree")):
                (wo_dir / f"{wo}.json").write_text(json.dumps({"wo": wo, "zone": lane, "tree": str(path)}))
            team = SimpleNamespace(t=SimpleNamespace(root=root, repo=root, base="main", lab=False, m={}), dir=root,
                                   manifest=self.team.manifest, team_json=lambda: {"lanes": {k: {} for k in lanes}},
                                   held=lambda k: k == "beta",
                                   session=lambda k: SimpleNamespace(key=k, display=f"Coord-{k}", agent=f"agent-{k}"))
            store = Store(root / "messages.db")
            with closing(store.db), patch("codeteam2.patrol.queue_refusals", return_value=[]), \
                    patch("codeteam2.patrol.patrol_squash_held", return_value=[]), \
                    patch("codeteam2.team.v1.lane_work") as lane_work:
                lane_work.side_effect = lambda t, n, r, now: (
                    [["wo-x", "working", "-"]] if n == "epsilon" else [], [], [], 0, [])
                ids = {}
                for lane in lanes:
                    ids[lane] = store.add("team", "Orc-X", "REQUEST", f"Coord-{lane}", lane, "Take this up")
                    store.mark(ids[lane], "delivered")
                    store.db.execute("UPDATE messages SET delivered_at=? WHERE id=?",
                                     ("2033-05-18T02:33:20+00:00", ids[lane]))
                for sender, lane in (("Coord-gamma", "gamma"), ("coord-delta", "delta"), ("COORD-THETA", "theta")):
                    reply = store.add("team", sender, "STATUS", "orc", "orc", f"Working on #{ids[lane]}")
                    store.mark(reply, "delivered")
                lines = patrol.findings(team, {}, {}, store, NOW)
                unanswered = [line for line in lines if "NOT TAKEN UP" in line]
                original = [line for line in unanswered if line.startswith(("alpha:", "beta:", "gamma:"))]
                tail = "2033-05-18 02:33, no ledger row, no lead, no landing, no lane message, no orchestrator answer"
                self.assertEqual(original, [f"alpha: REQUEST #{ids['alpha']} NOT TAKEN UP, delivered {tail}"])
                self.assertTrue(any(w in original[0] for w in patrol.WAKES))
                for lane, expected in (("delta", []), ("epsilon", []), ("zeta", []),
                                       ("eta", [f"eta: REQUEST #{ids['eta']} NOT TAKEN UP, delivered {tail}"]),
                                       ("theta", []), ("iota", []), ("kappa", [])):
                    with self.subTest(lane=lane):
                        self.assertEqual([line for line in unanswered if line.startswith(f"{lane}:")], expected)


if __name__ == "__main__":
    unittest.main()
