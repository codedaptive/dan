# codechi:test rit
"""session_agent_file (work order start-agent-check): the agent file a session was launched with, from the seat source and launch_agent."""
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from dan.model.errors import ManifestError
from dan.team.session_agent_file import session_agent_file

TEAM_JSON = {"lanes": {"a": {"workdir": "/w/lanes/a"}}}


def session(key, kind):
    return SimpleNamespace(key=key, display=f"Coord-{key}", kind=kind, agent=f"fake-{key}", cwd=Path("/elsewhere"))


@pytest.mark.parametrize("cfg, key, kind, expected, check_calls", [
    pytest.param({}, "a", "lane", Path("/w/lanes/a/.claude/agents/zone-coordinator.md"), True, id="lane"),
    pytest.param({}, "orc", "staff", Path("/w/repo/.claude/agents/repo-orchestrator.md"), False, id="orc"),
    pytest.param({}, "designer", "staff", Path("/w/design/.claude/agents/repo-designer.md"), False, id="designer"),
    pytest.param({"agent": ""}, "a", "lane", None, False, id="empty-agent-lane"),
    pytest.param({"agent": ""}, "orc", "staff", None, False, id="empty-agent-orc"),
    pytest.param({"agent": ""}, "designer", "staff", Path("/w/design/.claude/agents/repo-designer.md"), False,
                 id="empty-agent-designer"),
    pytest.param({}, "bare", "staff", None, False, id="bare"),
    pytest.param({}, "gone", "lane", None, False, id="unknown"),
])
def test_session_agent_file(team_inputs, cfg, key, kind, expected, check_calls):
    _, _, ports = team_inputs(Path("/w"), manifest={"repo": "/w/repo", "lane_coder": "zone-coordinator",
                                                  "orc_agent": "repo-orchestrator"},
                              assistants={"designer": {"tier": None, "home": "/w/design", "agent": "repo-designer"},
                                          "bare": {"tier": None, "home": "/w/bare"}})
    team = SimpleNamespace(ports=ports, cfg=cfg, team_json=lambda: TEAM_JSON)
    with patch.object(ports.seats, "launch_target", wraps=ports.seats.launch_target) as target:
        actual = session_agent_file(team, session(key, kind))
    assert actual == expected
    if check_calls:
        target.assert_called_once_with(TEAM_JSON, "a")


def test_session_agent_file_manifest_error(team_inputs):
    faults = []
    _, _, ports = team_inputs(Path("/w"), manifest={"lane_coder": "zone-coordinator"}, log=faults.append)
    team = SimpleNamespace(ports=ports, cfg={}, team_json=lambda: TEAM_JSON)
    with patch("dan.team.session_agent_file.seat_harness", side_effect=ManifestError("unsupported harness: grok")):
        assert session_agent_file(team, session("a", "lane")) is None
    assert len(faults) == 1
    assert "Coord-a" in faults[0]
    assert "fault" in faults[0].lower()
    assert "unsupported harness: grok" in faults[0]


@pytest.mark.parametrize("missing", ["ports", "team_json"])
def test_session_agent_file_without_v1_parts(team_inputs, tmp_path, missing):
    _, _, ports = team_inputs(tmp_path)
    team = SimpleNamespace(ports=ports, cfg={}, team_json=lambda: TEAM_JSON)
    setattr(team, missing, None)
    with patch.object(ports.seats, "launch_target", wraps=ports.seats.launch_target) as target:
        assert session_agent_file(team, session("a", "lane")) is None
    target.assert_not_called()
