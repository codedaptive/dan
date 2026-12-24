import json

from dan.hooks.zone_guard.rule_text import rule_text


def mode_subagent(ctx, d):
    ctx.output(json.dumps({"hookSpecificOutput": {
        "hookEventName": "SubagentStart",
        "additionalContext": (
            f"{rule_text(ctx)} Write in your request folder under `{ctx.TEAM_ROOT}/wo/{ctx.LANE}/`; "
            f"the zone folder `{ctx.TEAM_ROOT}/zwt/{ctx.LANE}` is the coordinator's, "
            "and the guard refuses a subagent's write there."
        ),
    }}))
