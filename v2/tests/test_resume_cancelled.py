"""resume_cancelled (work order start-agent-check): the missing-agent check's resume for this start was cancelled by
confirm_exit to keep background work. Unit tests: the pure function only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.resume_cancelled import resume_cancelled  # noqa: E402

START = 1_000_000.0
NOW = START + 100


class ResumeCancelledTests(unittest.TestCase):
    def test_every_case(self):
        cancelled = {"starting_at": START, "agents_resumed": START, "stopping_at": None, "bg_until": NOW + 500}
        cases = [
            ("cancelled", cancelled, True),
            ("no stopping_at field", {k: v for k, v in cancelled.items() if k != "stopping_at"}, True),
            ("exit still pending", {**cancelled, "stopping_at": NOW - 5}, False),
            ("no hold", {**cancelled, "bg_until": None}, False),
            ("no hold field", {k: v for k, v in cancelled.items() if k != "bg_until"}, False),
            ("hold over", {**cancelled, "bg_until": NOW}, False),
            ("hold over long ago", {**cancelled, "bg_until": NOW - 60}, False),
            ("no resume asked", {**cancelled, "agents_resumed": None}, False),
            ("no resume field", {k: v for k, v in cancelled.items() if k != "agents_resumed"}, False),
            ("resume for an earlier start", {**cancelled, "starting_at": START + 50}, False),
            ("empty", {}, False),
        ]
        for why, rec, want in cases:
            with self.subTest(why=why):
                self.assertIs(resume_cancelled(rec, NOW), want)


if __name__ == "__main__":
    unittest.main()
