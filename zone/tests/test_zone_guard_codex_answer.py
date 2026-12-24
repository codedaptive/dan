# codechi:test zut
import json

import pytest

from dan.hooks.codex_answer import codex_answer


@pytest.mark.parametrize("event,output,expected", [
    ("SessionStart", "", ""),
    ("PreToolUse", " \n\t", ""),
    ("PreToolUse", '{"permissionDecision": "deny", "reason": "R"}',
     {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                             "permissionDecisionReason": "R"}}),
    ("PreToolUse", '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "updatedInput": {"command": "c"}}}',
     {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                             "updatedInput": {"command": "c"}}}),
    ("PreToolUse", '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny", "permissionDecisionReason": "R"}}',
     {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                             "permissionDecisionReason": "R"}}),
    ("PreToolUse", '{"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow", "permissionDecisionReason": "R", "updatedInput": {"command": "c"}}}',
     {"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "allow",
                             "permissionDecisionReason": "R", "updatedInput": {"command": "c"}}}),
    *[(event, "T", {"hookSpecificOutput": {"hookEventName": event, "additionalContext": "T"}})
      for event in ("SessionStart", "SubagentStart", "UserPromptSubmit", "PostToolUse")],
    *[(event, "T", "") for event in ("Stop", "SubagentStop", "PreToolUse")],
    ("PostToolUse", '{"decision": "block", "reason": "x", "hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "y"}}',
     {"decision": "block", "reason": "x", "hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": "y"}}),
    ("Stop", '{"decision": "block", "reason": "x"}', {"decision": "block", "reason": "x"}),
])
def test_codex_answer(event, output, expected):
    result = codex_answer(event, output)
    assert (json.loads(result) if result else result) == expected
