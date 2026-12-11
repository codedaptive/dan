import json


def deny(reason: str) -> None:
    """Prints the PreToolUse answer that refuses the call, with the reason the caller is shown."""
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}))
