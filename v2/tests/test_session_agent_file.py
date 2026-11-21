"""session_agent_file (work order start-agent-check): the agent file a session was launched with, from v1's
launch_target and launch_agent. Unit tests: v1 is replaced by a fake on the module; no file is read."""
import importlib
import sys
import pytest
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
def test_session_agent_file(cfg, key, kind, expected, check_calls):
    calls = []
    targets = {"a": ("/w/lanes/a", "Coord-a", "zone-coordinator", "/r/a.md", "auto", "opus"),
               "orc": ("/w/repo", "Orc-Fake", "repo-orchestrator", "/r/orc.md", "auto", "opus"),
               "designer": ("/w/design", "designer", "repo-designer", "/r/designer.md", "auto", "opus"),
               "bare": ("/w/bare", "bare", "", "/r/bare.md", "auto", "opus")}

    def launch_target(t, team, name):
        calls.append((t, team, name))
        return targets[name]

    team = FakeTeam(cfg)
    with patch.object(mod, "v1", SimpleNamespace(launch_target=launch_target)):
        actual = session_agent_file(team, session(key, kind))
    if expected is None:
        assert actual is None
    else:
        assert actual == expected
    if check_calls:
        assert calls == [(team.t, TEAM_JSON, "a")]


@pytest.mark.parametrize("missing", ["t", "team_json"])
def test_session_agent_file_without_v1_parts(missing):
    calls = []
    no_t = FakeTeam()
    del no_t.t
    team = no_t if missing == "t" else SimpleNamespace(t=SimpleNamespace(), cfg={})
    with patch.object(mod, "v1", SimpleNamespace(launch_target=lambda *args: calls.append(args))):
        assert session_agent_file(team, session("a", "lane")) is None
    assert calls == []
