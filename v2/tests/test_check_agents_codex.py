# codechi:test zut
"""Codex agent checks use the team's agent TOMLs."""
import unittest
from pathlib import Path
from types import SimpleNamespace

from dan.team import check_agents as mod
from dan.testing.patrol import patrol_inputs
from test_check_agents import AGENT_TEXT, ALLOWED, FakeRuntime, session


class CheckAgentsCodexTests(unittest.TestCase):
    def test_check_agents(self):
        fixture = (Path(__file__).parent / "fixtures/codex/plugin/codex-home-agents/toy-helper.toml").read_text()
        rows = [
            ("all_valid", "valid", False, False, 0, True),
            ("reviewer_absent", "absent", False, False, 1, True),
            ("reviewer_missing_instructions", "incomplete", False, True, 1, True),
            ("markdown_does_not_count", "absent", True, True, 1, True),
            ("no_claude_source", "valid", False, False, 0, False),
            ("home_unset", "valid", False, False, 0, True),
        ]
        for name, reviewer, all_markdown, override, note_count, has_source in rows:
            with self.subTest(row=name):
                rt = FakeRuntime()
                rt.team.data.manifest.update({
                    "lanes": [{"name": "a", "harness": "codex"}],
                    "env": {"CODEX_HOME": "/wrong" if override else "{home}/codex"},
                })
                if name == "home_unset":
                    rt.team.data.manifest.pop("env")
                if has_source:
                    rt.team.data.manifest["claude_source"] = "{home}/claude"
                rt.team.cfg = {"session_env": {"a": {"CODEX_HOME": "{home}/codex"}}} if override else {}
                rt.team.expand = lambda value: str(value).replace("{home}", "/team")
                rt.team.ports = SimpleNamespace(seats=SimpleNamespace(
                    launch_target=lambda team, key: SimpleNamespace(cwd=Path("/w/a"), agent="zone-coordinator"),
                    data=rt.team.data,
                ))
                rt.team.team_json = lambda: {}
                rt.transcripts = {}
                roles = Path("/team/claude/agents")
                agents = Path("/team/codex/agents")
                files = patrol_inputs(roles, agents).files
                files.write_text(roles / "zone-coordinator.md", AGENT_TEXT)
                for agent in ALLOWED:
                    if all_markdown:
                        files.write_text(roles / f"{agent}.md", f"---\nname: {agent}\ndescription: Crew agent\n---\nWork.\n")
                    if agent == "change-reviewer" and reviewer == "absent":
                        continue
                    text = fixture.replace('name = "toy_helper"', f'name = "{agent}"')
                    if agent == "change-reviewer" and reviewer == "incomplete":
                        text = "".join(line for line in text.splitlines(keepends=True)
                                       if not line.startswith("developer_instructions ="))
                    files.write_text(agents / f"{agent}.toml", text)
                st = {"a": {"sid": "sid-a", "starting_at": 1000, "first_turn_seen": True}}
                mod.check_agents(files, Path("/turn"), rt, {"a": session("a")},
                                 {"a": "idle"}, st, 1060, set())
                if name == "home_unset":
                    self.assertFalse(any("CodexLaunchRefused" in line or "agent check Coord-a: has " in line
                                         for line in rt.logs))
                    self.assertEqual(rt.notes, [])
                    self.assertEqual(rt.stops, [])
                    self.assertNotIn("agents_checked", st["a"])
                    continue
                if has_source:
                    self.assertIn(
                        "agent check Coord-a: has change-reviewer, request-lead, test-runner" if not note_count
                        else "agent check Coord-a: has request-lead, test-runner",
                        rt.logs,
                    )
                    self.assertNotIn("agents_unchecked", st["a"])
                else:
                    self.assertEqual(st["a"].get("agents_unchecked"), 1000)
                self.assertEqual(st["a"].get("agents_checked"), 1000)
                self.assertEqual(rt.stops, [])
                self.assertEqual(len(rt.notes), note_count)
                if note_count:
                    self.assertEqual(rt.notes[0][2], "NOTE")
                    self.assertIn("change-reviewer", rt.notes[0][5])
