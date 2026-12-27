# codechi:test rit
"""A seat keeps the shared flags and settings, with the loop's model choice."""
import json
import tomllib

import pytest

from dan.manifest.launch import auto_mode_environment
from dan.model.team import Session
from dan.team.constants import CT_HOME
from dan.team.team import Team


@pytest.mark.parametrize("key,kind,display", [("orc", "staff", "Orchestrator"), ("alpha", "lane", "Coordinator-alpha")])
def test_seat_env_shape(tmp_path, team_inputs, key, kind, display):
    team = Team(*team_inputs(tmp_path, lanes=["alpha"], manifest={
        "orc_agent": "test-agent", "lane_coder": "test-agent", "permission_mode": "acceptEdits",
        "model": "test-model", "session_cache_ttl": "5m", "compact_window": 123456,
        "env": {"BASE_ONLY": "/x/base.toml", "KEEP_ME": "{home}/value"},
        "v2": {"mcp": False, "session_env": {display: {"BASE_ONLY": ""}}}},
                             env={"HOME": str(tmp_path)}))
    result = team.seat_env(Session(key, display, kind, key, tmp_path))
    assert set(result) == {"flags", "exports", "settings"}
    prefix = ["--agent", "test-agent", "--model", "test-model", "--permission-mode", "acceptEdits"]
    assert result["flags"][:len(prefix)] == prefix
    assert result["flags"][len(prefix)] == "--settings"
    assert json.loads(result["flags"][len(prefix) + 1]) == result["settings"]
    folder = "design/Orchestrator" if kind == "staff" else "workcrews/alpha"
    assert result["settings"] == {
        "autoMemoryDirectory": str(tmp_path / folder / "ledger/memory/auto"),
        "worktree": {"baseRef": "head"},
        "statusLine": {"type": "command", "command":
                       f"'{CT_HOME}/bin/codeteam-statusline' '{tmp_path}/team'"},
        "autoCompactWindow": 123456, "promptCacheTtl": "5m",
        "autoMode": {"environment": ["$defaults", *auto_mode_environment(tmp_path, CT_HOME)]}}
    exports = result["exports"]
    assert isinstance(exports, list) and all(isinstance(row, list) and len(row) == 2 for row in exports)
    assert not any(name == "BASE_ONLY" for name, _ in exports)
    assert ["KEEP_ME", str(tmp_path / "team/value")] in exports
    assert ["CODETEAM_RUNTIME", "herdr"] in exports
    assert ["HERDR_AGENT", "claude"] in exports
    assert ["MAKEFILES", str(CT_HOME / "zone" / "zone.mk")] in exports
    assert any(name == "PATH" and value.endswith(":/opt/homebrew/bin:$HOME/.local/bin:$PATH")
               for name, value in exports)
    assert ["CLAUDE_CODE_TASK_LIST_ID", None] in exports
    assert (["CODETEAM_ZONE", "pkg/alpha"] in exports) == (kind == "lane")
    if kind == "staff":
        assert not any(name == "CODETEAM_ZONE" for name, _ in exports)


@pytest.mark.parametrize(
    "docs_model,key,agent,expected",
    [
        pytest.param('docs_model = "docs-model"\n', "docs", "docs", "docs-model", id="docs-model-set"),
        pytest.param("", "docs", "docs", None, id="docs-model-unset"),
        pytest.param('docs_model = "docs-model"\n', "Helper", "test-agent", "staff-model", id="other-staff"),
    ],
)
def test_seat_env_model(tmp_path, team_inputs, docs_model, key, agent, expected):
    team = Team(*team_inputs(tmp_path, assistants={"docs": {"agent": "docs"}, "Helper": {"agent": "test-agent"}},
                             cfg={"staff_model": "staff-model"}, manifest={"land": tomllib.loads(docs_model),
                             "permission_mode": "acceptEdits", "model": "test-model"},
                             env={"HOME": str(tmp_path)}))
    result = team.seat_env(Session(key, key, "staff", key, tmp_path))
    if expected is None:
        assert "--model" not in result["flags"]
    else:
        prefix = ["--agent", agent, "--model", expected, "--permission-mode", "acceptEdits"]
        assert result["flags"][:len(prefix)] == prefix
    swt = [value for name, value in result["exports"] if name == "CODETEAM_SWT"]
    assert swt == ([None] if key == "docs" else [])
