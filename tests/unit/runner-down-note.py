#!/usr/bin/env python3
"""runner_down_note says what launchd says about a runner that is down (D497, codeteam-jj #4406). A unit test: the
input is `launchctl print` text."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "share"))
from codeteam_runner_down import runner_down_note  # noqa: E402

CRASHING = """gui/501/com.bob.codeteam-land.codeteam-jj = {
\tactive count = 0
\tstate = spawn scheduled
\tendpoints = {
\t\t"x" = {
\t\t\tstate = active
\t\t}
\t}
\truns = 412
\tlast exit code = 1
}
"""
WAITING = "gui/501/com.bob.codeteam-recheck.demo = {\n\tstate = waiting\n\tlast exit code = 0\n}\n"
ROOT, MANIFEST = Path("/x/team-codeteam-jj"), Path("/x/jj/teams/codeteam-jj.toml")


class RunnerDownNoteTests(unittest.TestCase):
    def test_runner_down_note(self):
        rows = [
            ("crashing", "landing queue runner not running", CRASHING,
             ["landing queue runner not running", "spawn scheduled", "exit code 1", "exits at start",
              "/x/team-codeteam-jj/land/queue-run.log", "codeteam-land /x/jj/teams/codeteam-jj.toml service install"], ["active"]),
            ("waiting", "recheck runner not running", WAITING,
             ["(launchd: waiting)", "/x/team-codeteam-jj/land/recheck-run.log"], ["exit code"]),
            ("no-answer", "validation runner not running", "",
             ["validation runner not running", "/x/team-codeteam-jj/land/validate-run.log",
              "codeteam-land /x/jj/teams/codeteam-jj.toml service install"], []),
        ]
        for case, message, launchd, present, absent in rows:
            with self.subTest(case=case):
                note = runner_down_note(message, launchd, ROOT, MANIFEST)
                for token in present:
                    self.assertIn(token, note)
                for token in absent:
                    self.assertNotIn(token, note)


if __name__ == "__main__":
    result = unittest.main(exit=False).result
    sys.exit(0 if result.wasSuccessful() else 1)
