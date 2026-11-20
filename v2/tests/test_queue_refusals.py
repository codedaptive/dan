"""ZUTs for queue_refusals: the last line of the queue runner's log, read through a patched Path.read_text (no real
files), and patrol.findings carrying its line with the patrol's other checks faked."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2 import patrol  # noqa: E402
from codeteam2.queue_refusals import queue_refusals  # noqa: E402

LAND = Path("/nonexistent-root/land")


class QueueRefusalsTest(unittest.TestCase):
    def run_on(self, text=None, error=None):
        asked = []

        def read_text(path, *args, **kwargs):
            asked.append(str(path))
            if error:
                raise error
            return text

        with patch("pathlib.Path.read_text", autospec=True, side_effect=read_text):
            found = queue_refusals(LAND)
        self.assertEqual(len(asked), 1)
        self.assertTrue(asked[0].endswith("land/queue-run.log"), asked[0])
        return found

    def test_last_line_refusal_is_reported(self):
        text = ("clean_idle: wo1 /x/wo/z/wo1 freed 10 MB\nlanded wo2\n"
                "landing or integration is checked out in /x/integration/c-int; only the landing tool moves them\n")
        self.assertEqual(self.run_on(text), [
            "LANDING REFUSED: landing or integration is checked out in /x/integration/c-int; "
            "only the landing tool moves them"])

    def test_only_the_last_line_counts(self):
        text = ("landing or integration is checked out in /x/integration/c-int; only the landing tool moves them\n"
                "clean_idle: wo1 /x/wo/z/wo1 freed 10 MB\n")
        self.assertEqual(self.run_on(text), [])

    def test_missing_log_gives_nothing(self):
        self.assertEqual(self.run_on(error=FileNotFoundError("queue-run.log")), [])

    def test_trailing_blank_lines_are_skipped(self):
        text = "landed wo2\nw1: Stage 3 review is not land\n\n   \n\t\n"
        self.assertEqual(self.run_on(text), ["LANDING REFUSED: w1: Stage 3 review is not land"])

    def test_each_marker_is_a_refusal(self):
        cases = (
            ("w1: Stage 3 review is not land", "LANDING REFUSED: w1: Stage 3 review is not land"),
            ("q-17.json: a queue entry without current Stage 2/3 records; run land again for w1",
             "LANDING REFUSED: q-17.json: a queue entry without current Stage 2/3 records; run land again for w1"),
            ("landing did not move: stale ref; the entry stays queued",
             "LANDING REFUSED: landing did not move: stale ref; the entry stays queued"),
            ("w2: under [land] v55 orc's work lands as zone orc, not by the git landing: wo-cut orc <name>",
             "LANDING REFUSED: w2: under [land] v55 orc's work lands as zone orc, not by the git landing: "
             "wo-cut orc <name>"),
            ("integration is checked out in /x/integration/c-int",
             "LANDING REFUSED: integration is checked out in /x/integration/c-int"),
        )
        for line, expected in cases:
            with self.subTest(line=line):
                self.assertEqual(self.run_on(f"landed wo2\n{line}\n"), [expected])


class PatrolCarriesRefusalTest(unittest.TestCase):
    def setUp(self):
        root = Path("/nonexistent-root")
        self.team = SimpleNamespace(t=SimpleNamespace(root=root, lab=False, m={}), dir=root,
                                    manifest="fake.toml", team_json=lambda: {"lanes": {"alpha": {}}},
                                    held=lambda k: False)
        self.store = SimpleNamespace(pending=lambda held=True: [])
        for target, kwargs in (("codeteam2.team.v1.lane_work", {"return_value": ([], [], [], 0, [])}),
                               ("codeteam2.team.v1.branch_leftovers", {"return_value": ([], [], [], 0, 0, 0)}),
                               ("codeteam2.patrol.running_lands", {"return_value": set()}),
                               ("codeteam2.patrol.waiting_reviews", {"return_value": []}),
                               ("codeteam2.patrol.stalled_work_orders", {"return_value": []}),
                               ("codeteam2.patrol.team_idle", {"return_value": None})):
            p = patch(target, **kwargs)
            p.start()
            self.addCleanup(p.stop)

    def test_findings_carry_the_refusal_and_it_wakes(self):
        with patch("codeteam2.patrol.queue_refusals", return_value=["LANDING REFUSED: x"]) as refusals:
            lines = patrol.findings(self.team, {"alpha": "working"}, {}, self.store, 2_000_000_000.0)
        self.assertIn("LANDING REFUSED: x", lines)
        self.assertEqual(refusals.call_args.args, (Path("/nonexistent-root/land"),))
        self.assertIn("LANDING REFUSED", patrol.WAKES)


if __name__ == "__main__":
    unittest.main()
