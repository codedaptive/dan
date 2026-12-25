# codechi:test rit
"""Permission-question recognition (SPEC-permission-prompt-2026-11-30 §1)."""
import pytest

from dan.screen.permission_prompt import permission_prompt
from loop_support import (SCREEN_EMPTY, SCREEN_PERMISSION, SCREEN_PERMISSION_FITTED, SCREEN_PERMISSION_NO_COMMAND,
                      SCREEN_PERMISSION_QUOTED, SCREEN_PERMISSION_THREE, SCREEN_SUGGESTION, SCREEN_TYPED)


@pytest.mark.parametrize("text, expected", [
    pytest.param(SCREEN_PERMISSION, {"no": "2", "command": "bash -c 'rm -rf /tmp/scratch'", "selected": "1"}, id="two-rows"),
    pytest.param(SCREEN_PERMISSION_FITTED, {"no": "2", "command": "bash -c 'rm -rf /tmp/scratch'", "selected": "1"}, id="fitted-title"),
    pytest.param(SCREEN_PERMISSION_THREE, {"no": "3", "command": "bash -c 'rm -rf /tmp/scratch'", "selected": "1"}, id="three-rows"),
    pytest.param(SCREEN_PERMISSION_NO_COMMAND, {"no": "2", "command": None, "selected": "1"}, id="no-command"),
    pytest.param(SCREEN_TYPED, None, id="draft"),
    pytest.param(SCREEN_EMPTY, None, id="empty"),
    pytest.param(SCREEN_SUGGESTION, None, id="suggestion"),
    pytest.param(SCREEN_PERMISSION_QUOTED, None, id="quoted-above-input"),
    pytest.param(
        "Bash command\nDo you want to proceed?\n"
        "Yes, go ahead and delete it.\nNo, keep the folder.",
        None, id="quoted-yes-no-lines",
    ),
    pytest.param(
        "Do you want to proceed?\nNo, not yet.\n────────────\n"
        "❯\xa0Yes, run it\n────────────",
        None, id="draft-yes-in-input-box",
    ),
    pytest.param(
        "Edit file\nDo you want to make this edit to app.py?\n❯ 1. Yes\n"
        "2. Yes, allow all edits during this session (shift+tab)\n"
        "3. No, and tell Claude what to do differently (esc)",
        {"no": "3", "command": None, "selected": "1"}, id="edit-file",
    ),
    pytest.param(
        "Edit file\nDo you want to create notes.md?\n❯ 1. Yes\n"
        "2. No, and tell Claude what to do differently (esc)",
        {"no": "2", "command": None, "selected": "1"}, id="create-file",
    ),
    pytest.param(
        "Fetch\nDo you want to allow Claude to fetch this content?\n❯ 1. Yes\n"
        "2. No, and tell Claude what to do differently (esc)",
        {"no": "2", "command": None, "selected": "1"}, id="web-fetch",
    ),
    pytest.param(
        "Tool use\nDo you want to proceed?\n❯ 1. Yes\n"
        "2. No, and tell Claude what to do differently (esc)",
        {"no": "2", "command": None, "selected": "1"}, id="mcp-tool",
    ),
    pytest.param(
        "Tool use\nDo you want to proceed?\n❯ Yes\n"
        "No, and tell Claude what to do differently (esc)",
        {"no": None, "command": None, "selected": "Yes"}, id="hidden-index",
    ),
    pytest.param(
        "Edit file\nDo you want to make this edit to app.py?\n1. Yes\n"
        "2. Yes, allow all edits during this session (shift+tab)\n"
        "❯ 3. No, and tell Claude what to do differently (esc)",
        {"no": "3", "command": None, "selected": "3"}, id="selected-no",
    ),
    pytest.param(
        "Earlier this dialog appeared:\nEdit file\nDo you want to make this edit to app.py?\n"
        "❯ 1. Yes\n2. No, and tell Claude what to do differently (esc)\n❯ Type a message",
        None, id="edit-quoted-above-input",
    ),
])
def test_permission_prompt(text, expected):
    assert permission_prompt(text) == expected
