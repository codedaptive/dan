import json
from collections.abc import Callable

from dan.hooks.session import Session


def lead_start_gate(ctx: Session, tool_input: dict, dirty_folders: Callable | None) -> bool:
    if tool_input.get("subagent_type") != "request-lead" or dirty_folders is None:
        return False
    try:
        if ctx.TEAM_ROOT is None:
            raise ValueError("TEAM_ROOT is unset")
        folders = dirty_folders(ctx.ports.files, ctx.TEAM_ROOT / "wo", {})
    except Exception as error:
        print(f"Dirty-folders check could not run: {error}. Allowing the lead start.", file=ctx.stderr)
        return False
    if not folders:
        return False

    lines = [f"{item.folder}: {item.why}" for item in folders]
    lines.append("Run the following, then start the lead again:")
    lines.extend(dict.fromkeys(item.command for item in folders))
    ctx.output(json.dumps({"hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "deny",
        "permissionDecisionReason": "\n".join(lines),
    }}))
    return True
