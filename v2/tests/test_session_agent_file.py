"""session_agent_file (work order start-agent-check): the agent file a session was launched with, from v1's
launch_target and launch_agent. Unit tests: v1 is replaced by a fake on the module; no file is read."""
import importlib
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
mod = importlib.import_module("codeteam2.session_agent_file")
session_agent_file = mod.session_agent_file

TEAM_JSON = {"lanes": {"a": {}}}


class FakeTeam:
    def __init__(self, cfg=None):
        self.t = SimpleNamespace(name="fake-t")
        self.cfg = cfg if cfg is not None else {}

    def team_json(self):
        return TEAM_JSON


def session(key, kind):
    return SimpleNamespace(key=key, display=f"Coord-{key}", kind=kind, agent=f"fake-{key}", cwd=Path("/elsewhere"))


class SessionAgentFileTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.targets = {"a": ("/w/lanes/a", "Coord-a", "zone-coordinator", "/r/a.md", "auto", "opus"),
                        "orc": ("/w/repo", "Orc-Fake", "repo-orchestrator", "/r/orc.md", "auto", "opus"),
                        "designer": ("/w/design", "designer", "repo-designer", "/r/designer.md", "auto", "opus"),
                        "bare": ("/w/bare", "bare", "", "/r/bare.md", "auto", "opus")}

        def launch_target(t, team, name):
            self.calls.append((t, team, name))
            return self.targets[name]
        p = patch.object(mod, "v1", SimpleNamespace(launch_target=launch_target))
        p.start()
        self.addCleanup(p.stop)

    def test_a_lane_s_agent_file_is_under_its_launch_folder(self):
        team = FakeTeam()
        self.assertEqual(session_agent_file(team, session("a", "lane")),
                         Path("/w/lanes/a/.claude/agents/zone-coordinator.md"))
        self.assertEqual(self.calls, [(team.t, TEAM_JSON, "a")])

    def test_the_orchestrator_and_an_assistant(self):
        team = FakeTeam()
        self.assertEqual(session_agent_file(team, session("orc", "staff")),
                         Path("/w/repo/.claude/agents/repo-orchestrator.md"))
        self.assertEqual(session_agent_file(team, session("designer", "staff")),
                         Path("/w/design/.claude/agents/repo-designer.md"))

    def test_an_empty_agent_in_the_manifest_leaves_lanes_and_orc_without_a_file(self):
        team = FakeTeam({"agent": ""})
        self.assertIsNone(session_agent_file(team, session("a", "lane")))
        self.assertIsNone(session_agent_file(team, session("orc", "staff")))
        self.assertEqual(session_agent_file(team, session("designer", "staff")),
                         Path("/w/design/.claude/agents/repo-designer.md"))

    def test_a_session_launched_without_an_agent_has_no_file(self):
        self.assertIsNone(session_agent_file(FakeTeam(), session("bare", "staff")))

    def test_a_session_unknown_to_v1_has_no_file(self):
        self.assertIsNone(session_agent_file(FakeTeam(), session("gone", "lane")))

    def test_a_team_without_v1_parts_has_no_file(self):
        no_t = FakeTeam()
        del no_t.t
        self.assertIsNone(session_agent_file(no_t, session("a", "lane")))
        self.assertIsNone(session_agent_file(SimpleNamespace(t=SimpleNamespace(), cfg={}), session("a", "lane")))
        self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
