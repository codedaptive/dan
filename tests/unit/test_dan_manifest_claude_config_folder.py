# codechi:test zut
from pathlib import Path

import pytest
from dan.manifest.claude_config_folder import claude_config_folder


@pytest.mark.parametrize(
    "exports,env,expected",
    [
        pytest.param({"CLAUDE_CONFIG_DIR": ""}, {"CLAUDE_CONFIG_DIR": "/e"}, Path("/h/.claude"), id="export-empty"),
        pytest.param({"CLAUDE_CONFIG_DIR": None}, {"CLAUDE_CONFIG_DIR": "/e"}, Path("/h/.claude"), id="export-none"),
        pytest.param({}, {"CLAUDE_CONFIG_DIR": ""}, Path("/h/.claude"), id="env-empty"),
        pytest.param({}, {"CLAUDE_CONFIG_DIR": "/e"}, Path("/e"), id="env-absolute"),
        pytest.param({"CLAUDE_CONFIG_DIR": "/x"}, {"CLAUDE_CONFIG_DIR": "/e"}, Path("/x"), id="export-precedence"),
        pytest.param({"CLAUDE_CONFIG_DIR": "cfg"}, {}, Path("/w/cfg"), id="export-relative"),
        pytest.param({}, {}, Path("/h/.claude"), id="unset"),
    ],
)
def test_claude_config_folder(exports, env, expected):
    assert claude_config_folder(exports, env, "/h", "/w") == expected
