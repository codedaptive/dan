# codechi:test zut
"""Hook decisions. tests/program/test_service_entries.py exercises the real script."""
import json

import pytest

from dan.hooks.shell_loop_guard.main import decide


def test_a_loop_is_refused():
    output = decide(json.dumps({"tool_name": "Bash", "tool_input": {"command": "for f in a; do :; done"}}))
    assert json.loads(output)["hookSpecificOutput"]["permissionDecision"] == "deny"


@pytest.mark.parametrize("stdin", ["{not json", json.dumps({"tool_name": "Bash", "tool_input": {"command": "ls"}})])
def test_unreadable_input_and_a_plain_command_go_through(stdin):
    assert decide(stdin) == ""
