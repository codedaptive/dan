import json

from zone_guard.rule_text import rule_text


def mode_subagent(d):
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": rule_text()}}))
