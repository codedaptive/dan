import json


def deny(ctx, reason: str) -> None:
    """Prints the PreToolUse answer that refuses the call, with the reason the caller is shown."""
    ctx.output(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
