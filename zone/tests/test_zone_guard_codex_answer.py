# codechi:test zut
import json

import pytest

from dan.hooks.codex_answer import codex_answer


@pytest.mark.parametrize("event,output,expected", [
    ("SessionStart", "", ""),
    ("PreToolUse", '{"permissionDecision":"deny","reason":"R"}',
     {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                             "permissionDecisionReason": "R"}}),
    ("PreToolUse", '{"hookSpecificOutput":{"hookEventName":"PreToolUse","updatedInput":{"command":"c"}}}',
     {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                             "updatedInput": {"command": "c"}}}),
    ("SessionStart", "context", {"hookSpecificOutput": {"hookEventName": "SessionStart",
                                                         "additionalContext": "context"}}),
    ("SubagentStart", "context", {"hookSpecificOutput": {"hookEventName": "SubagentStart",
                                                          "additionalContext": "context"}}),
    ("PostToolUse", "context", {"hookSpecificOutput": {"hookEventName": "PostToolUse",
                                                       "additionalContext": "context"}}),
    ("Stop", '{"decision":"block","reason":"R"}', {"decision": "block", "reason": "R"}),
    ("SubagentStop", "context", ""),
])
def test_codex_answer(event, output, expected):
    result = codex_answer(event, output)
    assert (json.loads(result) if result else result) == expected
