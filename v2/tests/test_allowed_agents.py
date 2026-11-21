"""allowed_agents (work order start-agent-check): the names in an agent file's Agent(...) allow-list, read from the
tools line of its front matter. Unit tests: the pure function only, over texts written here."""
import sys
import pytest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.allowed_agents import allowed_agents  # noqa: E402

REAL_TOOLS = ("tools: Read, Glob, Grep, Bash, Write, Edit, SendMessage, Agent(request-lead, change-reviewer, "
              "spec-guard-check, root-cause-investigator, test-runner), TaskCreate, mcp__codegraph__codegraph_explore")


def agent_file(*front, body="# Role\n\nDo the work.\n"):
    return "---\n" + "".join(line + "\n" for line in front) + "---\n" + body


@pytest.mark.parametrize("text, expected", [
    pytest.param(agent_file("name: zone-coordinator", "description: one lane", REAL_TOOLS, "model: opus"),
                 ["request-lead", "change-reviewer", "spec-guard-check", "root-cause-investigator", "test-runner"],
                 id="real-tools-line"),
    pytest.param(agent_file("tools: Read, Agent(  b-lead ,a-coder,, ,c-runner, ), Bash"),
                 ["b-lead", "a-coder", "c-runner"], id="stripped-names"),
    pytest.param(agent_file("tools: Read, Agent, Bash"), [], id="bare-agent"),
    pytest.param(agent_file("tools: Read, Bash, Edit"), [], id="no-agent"),
    pytest.param(agent_file("name: x", "model: opus"), [], id="no-tools"),
    pytest.param("# Role\n\n" + REAL_TOOLS + "\n", [], id="no-front-matter"),
    pytest.param("", [], id="empty"),
    pytest.param(agent_file("name: x", body="# Role\n\n" + REAL_TOOLS + "\n"), [], id="body-tools"),
    pytest.param(agent_file("description: starts Agent(request-lead) when asked", "tools: Read, Bash"), [],
                 id="agent-on-another-line"),
    pytest.param(agent_file("tools: Read, Agent(), Bash"), [], id="empty-group"),
])
def test_allowed_agents(text, expected):
    assert allowed_agents(text) == expected
