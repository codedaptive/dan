"""agent_check_action (work order start-agent-check): what the missing-agent check does for one start: nothing once
checked, ok, one resume, or an alert after the resume. Unit tests: the pure function only."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.agent_check_action import agent_check_action  # noqa: E402

START = 1_000_000.0


class AgentCheckActionTests(unittest.TestCase):
    def test_a_checked_start_needs_nothing(self):
        rec = {"starting_at": START, "agents_checked": START}
        self.assertIsNone(agent_check_action(rec, ["test-runner"]))
        self.assertIsNone(agent_check_action(rec, []))
        self.assertIsNone(agent_check_action({**rec, "agents_resumed": START - 60}, ["test-runner"]))

    def test_no_start_recorded_needs_nothing(self):
        # Both fields absent compare equal: there is no start to check.
        self.assertIsNone(agent_check_action({}, ["a"]))

    def test_nothing_missing_is_ok(self):
        self.assertEqual(agent_check_action({"starting_at": START}, []), "ok")
        self.assertEqual(agent_check_action({"starting_at": START, "agents_checked": START - 60,
                                             "agents_resumed": START - 60}, []), "ok")

    def test_missing_on_a_first_start_resumes(self):
        self.assertEqual(agent_check_action({"starting_at": START}, ["test-runner"]), "resume")
        self.assertEqual(agent_check_action({"starting_at": START, "agents_checked": START - 600,
                                             "agents_resumed": None}, ["a", "b"]), "resume")

    def test_missing_after_the_resume_alerts(self):
        rec = {"starting_at": START, "agents_checked": START - 60, "agents_resumed": START - 60}
        self.assertEqual(agent_check_action(rec, ["test-runner"]), "alert")


if __name__ == "__main__":
    unittest.main()
