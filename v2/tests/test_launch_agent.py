"""launch_agent (work order start-agent-check): the agent a session is launched as. A manifest that sets agent to
an empty value launches lanes and the orchestrator with none; assistants keep theirs. Unit tests: the pure function."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.launch_agent import launch_agent  # noqa: E402


class LaunchAgentTests(unittest.TestCase):
    def test_no_agent_key_keeps_the_agent(self):
        for kind, key in (("lane", "a"), ("staff", "orc"), ("staff", "designer")):
            with self.subTest(kind=kind, key=key):
                self.assertEqual(launch_agent({}, kind, key, "zone-coordinator"), "zone-coordinator")

    def test_a_set_agent_key_keeps_the_agent(self):
        self.assertEqual(launch_agent({"agent": "custom"}, "lane", "a", "zone-coordinator"), "zone-coordinator")
        self.assertEqual(launch_agent({"agent": True}, "staff", "orc", "repo-orchestrator"), "repo-orchestrator")

    def test_an_empty_agent_key_clears_lanes_and_orc(self):
        for empty in ("", None, False):
            with self.subTest(empty=empty):
                self.assertEqual(launch_agent({"agent": empty}, "lane", "a", "zone-coordinator"), "")
                self.assertEqual(launch_agent({"agent": empty}, "staff", "orc", "repo-orchestrator"), "")

    def test_assistants_keep_theirs(self):
        self.assertEqual(launch_agent({"agent": ""}, "staff", "designer", "repo-designer"), "repo-designer")


if __name__ == "__main__":
    unittest.main()
