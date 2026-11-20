"""ZUTs for queue_refusals: the last line of the queue runner's log while the runner is still writing it, read through
a patched Path.stat and Path.read_text (no real files)."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.queue_refusals import queue_refusals  # noqa: E402

LAND = Path("/nonexistent-root/land")
NOW = 2_000_000_000.0
CHECKED_OUT = "landing or integration is checked out in /x/integration/c-int; only the landing tool moves them"


class QueueRefusalsTest(unittest.TestCase):
    def run_on(self, text="", mtime=NOW - 30, stat_error=None, read_error=None):
        """queue_refusals on a fake log; also returns the paths stat and read_text were asked for."""
        statted, read = [], []

        def stat(path, *args, **kwargs):
            statted.append(str(path))
            if stat_error:
                raise stat_error
            return SimpleNamespace(st_mtime=mtime)

        def read_text(path, *args, **kwargs):
            read.append(str(path))
            if read_error:
                raise read_error
            return text

        with patch("pathlib.Path.stat", autospec=True, side_effect=stat), \
                patch("pathlib.Path.read_text", autospec=True, side_effect=read_text):
            found = queue_refusals(LAND, NOW)
        self.assertEqual(statted, ["/nonexistent-root/land/queue-run.log"])
        return found, read

    def test_last_line_refusal_is_reported(self):
        found, read = self.run_on(f"clean_idle: wo1 /x/wo/z/wo1 freed 10 MB\nlanded wo2\n{CHECKED_OUT}\n")
        self.assertEqual(found, ["LANDING REFUSED: landing or integration is checked out in /x/integration/c-int; "
                                 "only the landing tool moves them"])
        self.assertEqual(read, ["/nonexistent-root/land/queue-run.log"])

    def test_only_the_last_line_counts(self):
        found, _ = self.run_on(f"{CHECKED_OUT}\nclean_idle: wo1 /x/wo/z/wo1 freed 10 MB\n")
        self.assertEqual(found, [])

    def test_missing_log_gives_nothing(self):
        found, read = self.run_on(stat_error=FileNotFoundError("queue-run.log"))
        self.assertEqual(found, [])
        self.assertEqual(read, [])

    def test_unreadable_log_gives_nothing(self):
        found, _ = self.run_on(read_error=PermissionError("queue-run.log"))
        self.assertEqual(found, [])

    def test_trailing_blank_lines_are_skipped(self):
        found, _ = self.run_on(f"landed wo2\n{CHECKED_OUT}\n\n   \n\t\n")
        self.assertEqual(found, ["LANDING REFUSED: landing or integration is checked out in /x/integration/c-int; "
                                 "only the landing tool moves them"])

    def test_fresh_log_reports_the_refusal(self):
        found, _ = self.run_on(f"landed wo2\n{CHECKED_OUT}\n", mtime=NOW - 30)
        self.assertEqual(found, ["LANDING REFUSED: landing or integration is checked out in /x/integration/c-int; "
                                 "only the landing tool moves them"])

    def test_old_log_gives_nothing_and_is_not_read(self):
        found, read = self.run_on(f"landed wo2\n{CHECKED_OUT}\n", mtime=NOW - 61 * 60)
        self.assertEqual(found, [])
        self.assertEqual(read, [])

    def test_each_marker_is_a_refusal(self):
        cases = (
            ("q-17.json: a queue entry without current Stage 2/3 records; run land again for w1",
             "LANDING REFUSED: q-17.json: a queue entry without current Stage 2/3 records; run land again for w1"),
            ("landing did not move: stale ref; the entry stays queued",
             "LANDING REFUSED: landing did not move: stale ref; the entry stays queued"),
            ("w2: under [land] v55 orc's work lands as zone orc, not by the git landing: wo-cut orc <name>",
             "LANDING REFUSED: w2: under [land] v55 orc's work lands as zone orc, not by the git landing: "
             "wo-cut orc <name>"),
        )
        for line, expected in cases:
            with self.subTest(line=line):
                self.assertEqual(self.run_on(f"landed wo2\n{line}\n")[0], [expected])


if __name__ == "__main__":
    unittest.main()
