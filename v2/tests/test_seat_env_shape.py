# codechi:test rit
"""A seat keeps the shared flags and settings, with the loop's model choice."""
import json
import tomllib

import pytest

from dan.manifest.launch import auto_mode_environment
from dan.model.env_prefix import env_prefix
from dan.model.team import Session
from dan.team.constants import CT_HOME
from dan.team.team import Team
from dan.testing.team import SAVE_PUSH_OFF


@pytest.mark.parametrize("key,kind,display", [("orc", "staff", "Orc-Fixture"), ("alpha", "lane", "Coord-alpha")])
def test_seat_env_shape(tmp_path, team_inputs, key, kind, display):
    team = Team(*team_inputs(tmp_path, lanes=["alpha"], manifest={
        "orc_agent": "test-agent", "lane_coder": "test-agent", "permission_mode": "acceptEdits",
        "model": "test-model", "session_cache_ttl": "5m", "compact_window": 123456,
        "env": {"BASE_ONLY": "/x/base.toml", "KEEP_ME": "{home}/value"},
        "v2": {"mcp": False, "session_env": {display: {"BASE_ONLY": ""}}}}), SAVE_PUSH_OFF)
    result = team.seat_env(Session(key, display, kind, key, tmp_path))
    keys_match = set(result) == {"flags", "exports", "settings"}
    assert keys_match
    prefix = ["--agent", "test-agent", "--model", "test-model", "--permission-mode", "acceptEdits"]
    prefix_matches = result["flags"][:len(prefix)] == prefix
    assert prefix_matches
    has_settings_flag = result["flags"][len(prefix)] == "--settings"
    assert has_settings_flag
    encoded_settings_match = json.loads(result["flags"][len(prefix) + 1]) == result["settings"]
    assert encoded_settings_match
    folder = "design/Orc-Fixture" if kind == "staff" else "workcrews/alpha"
    settings_match = result["settings"] == {
        "autoMemoryDirectory": str(tmp_path / folder / "ledger/memory/auto"),
        "worktree": {"baseRef": "head"},
        "statusLine": {"type": "command", "command":
                       f"'{CT_HOME}/bin/codeteam-statusline' '{tmp_path}/team/questions.md'"},
        "autoCompactWindow": 123456, "promptCacheTtl": "5m",
        "autoMode": {"environment": ["$defaults", *auto_mode_environment(tmp_path, CT_HOME)]}}
    assert settings_match
    exports = result["exports"]
    exports_are_pairs = isinstance(exports, list) and all(isinstance(row, list) and len(row) == 2 for row in exports)
    assert exports_are_pairs
    assert not any(name == "BASE_ONLY" for name, _ in exports)
    keeps_value = ["KEEP_ME", str(tmp_path / "team/value")] in exports
    assert keeps_value
    uses_herdr = ["CODETEAM_RUNTIME", "herdr"] in exports
    assert uses_herdr
    names_agent = ["HERDR_AGENT", "claude"] in exports
    assert names_agent
    uses_zone_mk = ["MAKEFILES", str(CT_HOME / "zone" / "zone.mk")] in exports
    assert uses_zone_mk
    assert any(name == "PATH" and value.endswith(":/opt/homebrew/bin:$HOME/.local/bin:$PATH")
               for name, value in exports)
    unsets_task_list = ["CLAUDE_CODE_TASK_LIST_ID", None] in exports
    assert unsets_task_list
    zone_matches_kind = (["CODETEAM_ZONE", "pkg/alpha"] in exports) == (kind == "lane")
    assert zone_matches_kind
    if kind == "staff":
        staff_omits_zone = not any(name == "CODETEAM_ZONE" for name, _ in exports)
        assert staff_omits_zone
        staff_omits_legacy_zone = not any(name == env_prefix() + "ZONE" for name, _ in exports)
        assert staff_omits_legacy_zone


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
                             "permission_mode": "acceptEdits", "model": "test-model"}), SAVE_PUSH_OFF)
    result = team.seat_env(Session(key, key, "staff", key, tmp_path))
    if expected is None:
        omits_model = "--model" not in result["flags"]
        assert omits_model
    else:
        prefix = ["--agent", agent, "--model", expected, "--permission-mode", "acceptEdits"]
        prefix_matches = result["flags"][:len(prefix)] == prefix
        assert prefix_matches
    swt = [value for name, value in result["exports"] if name == "CODETEAM_SWT"]
    swt_matches_role = swt == ([None] if key == "docs" else [])
    assert swt_matches_role
