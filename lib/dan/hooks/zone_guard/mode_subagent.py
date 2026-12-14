import json

from dan.hooks.zone_guard.rule_text import rule_text


def mode_subagent(ctx, d):
    ctx.output(json.dumps({"hookSpecificOutput": {"hookEventName": "SubagentStart", "additionalContext": rule_text(ctx)}}))
