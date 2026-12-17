# codechi:test rit
"""Permission-question recognition (SPEC-permission-prompt-2026-11-30 §1)."""
import pytest

from dan.screen.permission_prompt import permission_prompt
from loop_support import (SCREEN_EMPTY, SCREEN_PERMISSION, SCREEN_PERMISSION_FITTED, SCREEN_PERMISSION_NO_COMMAND,
                      SCREEN_PERMISSION_QUOTED, SCREEN_PERMISSION_THREE, SCREEN_SUGGESTION, SCREEN_TYPED)


@pytest.mark.parametrize("text, expected", [
    pytest.param(SCREEN_PERMISSION, {"no": "2", "command": "bash -c 'rm -rf /tmp/scratch'"}, id="two-rows"),
    pytest.param(SCREEN_PERMISSION_FITTED, {"no": "2", "command": "bash -c 'rm -rf /tmp/scratch'"}, id="fitted-title"),
    pytest.param(SCREEN_PERMISSION_THREE, {"no": "3", "command": "bash -c 'rm -rf /tmp/scratch'"}, id="three-rows"),
    pytest.param(SCREEN_PERMISSION_NO_COMMAND, {"no": "2", "command": None}, id="no-command"),
    pytest.param(SCREEN_TYPED, None, id="draft"),
    pytest.param(SCREEN_EMPTY, None, id="empty"),
    pytest.param(SCREEN_SUGGESTION, None, id="suggestion"),
    pytest.param(SCREEN_PERMISSION_QUOTED, None, id="quoted-above-input"),
])
def test_permission_prompt(text, expected):
    assert permission_prompt(text) == expected
