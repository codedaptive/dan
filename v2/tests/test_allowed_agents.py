"""allowed_agents (work order start-agent-check): the names in an agent file's Agent(...) allow-list, read from the
tools line of its front matter. Unit tests: the pure function only, over texts written here."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.allowed_agents import allowed_agents  # noqa: E402

REAL_TOOLS = ("tools: Read, Glob, Grep, Bash, Write, Edit, SendMessage, Agent(request-lead, change-reviewer, "
              "spec-guard-check, root-cause-investigator, test-runner), TaskCreate, mcp__codegraph__codegraph_explore")


def agent_file(*front, body="# Role\n\nDo the work.\n"):
    return "---\n" + "".join(line + "\n" for line in front) + "---\n" + body


class AllowedAgentsTests(unittest.TestCase):
    def test_the_real_tools_line(self):
        text = agent_file("name: zone-coordinator", "description: one lane", REAL_TOOLS, "model: opus")
        self.assertEqual(allowed_agents(text), ["request-lead", "change-reviewer", "spec-guard-check",
                                                "root-cause-investigator", "test-runner"])

    def test_names_are_stripped_and_empties_dropped_in_order(self):
        text = agent_file("tools: Read, Agent(  b-lead ,a-coder,, ,c-runner, ), Bash")
        self.assertEqual(allowed_agents(text), ["b-lead", "a-coder", "c-runner"])

    def test_agent_without_parentheses_allows_no_list(self):
        self.assertEqual(allowed_agents(agent_file("tools: Read, Agent, Bash")), [])

    def test_a_tools_line_without_agent(self):
        self.assertEqual(allowed_agents(agent_file("tools: Read, Bash, Edit")), [])

    def test_no_tools_line(self):
        self.assertEqual(allowed_agents(agent_file("name: x", "model: opus")), [])

    def test_no_front_matter(self):
        self.assertEqual(allowed_agents("# Role\n\n" + REAL_TOOLS + "\n"), [])
        self.assertEqual(allowed_agents(""), [])

    def test_a_tools_line_after_the_front_matter_is_not_read(self):
        text = agent_file("name: x", body="# Role\n\n" + REAL_TOOLS + "\n")
        self.assertEqual(allowed_agents(text), [])

    def test_agent_named_on_another_front_matter_line_is_not_read(self):
        text = agent_file("description: starts Agent(request-lead) when asked", "tools: Read, Bash")
        self.assertEqual(allowed_agents(text), [])

    def test_an_empty_agent_group(self):
        self.assertEqual(allowed_agents(agent_file("tools: Read, Agent(), Bash")), [])


if __name__ == "__main__":
    unittest.main()
