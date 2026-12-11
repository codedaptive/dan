"""launch_agent (work order start-agent-check): the agent a session is launched as. A manifest that sets agent to
an empty value launches lanes and the orchestrator with none; assistants keep theirs. Unit tests: the pure function."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from codeteam2.launch_agent import launch_agent  # noqa: E402


@pytest.mark.parametrize("cfg, kind, key, agent, expected", [
    *[pytest.param({}, kind, key, "zone-coordinator", "zone-coordinator", id=f"missing-{key}")
      for kind, key in (("lane", "a"), ("staff", "orc"), ("staff", "designer"))],
    pytest.param({"agent": "custom"}, "lane", "a", "zone-coordinator", "zone-coordinator", id="custom-lane"),
    pytest.param({"agent": True}, "staff", "orc", "repo-orchestrator", "repo-orchestrator", id="true-orc"),
    *[pytest.param({"agent": empty}, kind, key, agent, "", id=f"{empty!r}-{key}")
      for empty in ("", None, False)
      for kind, key, agent in (("lane", "a", "zone-coordinator"), ("staff", "orc", "repo-orchestrator"))],
    pytest.param({"agent": ""}, "staff", "designer", "repo-designer", "repo-designer", id="assistant"),
])
def test_launch_agent(cfg, kind, key, agent, expected):
    assert launch_agent(cfg, kind, key, agent) == expected
