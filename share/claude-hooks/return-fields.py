#!/usr/bin/env python3
"""PostToolUse on Agent and Task: a completed subagent return that lacks the fields its agent file asks for is
named to the caller as additional context (Bob's ruling, Tatertot Stage 4 §4.3).

The count in workcrews/cli/ledger/reports/tt4-return-fields-count.md found 589 of 12,980 returns lacking fields;
the lead then acted on a guess. Naming the missing fields at once lets it ask the subagent again. The hook only
adds context, never blocks, and prints nothing for any input it cannot read: a fault here must not fail the call."""
import json
import re
import sys
from pathlib import Path

# Claude Code prefixes a summary of the tools used; it is not part of the agent's own return.
TOOLS_USED = re.compile(r"<tools-used-before-summary>.*?</tools-used-before-summary>", re.S)


def decide(raw: str) -> str:
    """The hook's stdout for one call's input: the missing-fields context, or ""."""
    try:
        sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
        sys.path.insert(0, str(Path(__file__).resolve().parent))
        from return_fields_missing import return_fields_missing
        data = json.loads(raw)
        response = data.get("tool_response")
        if data.get("tool_name") not in ("Agent", "Task") or not isinstance(response, dict) \
                or response.get("status") != "completed":
            return ""
        tool_input = data.get("tool_input") or {}
        agent = response.get("agentType") or tool_input.get("subagent_type")
        content = response["content"]
        text = content if isinstance(content, str) else TOOLS_USED.sub(
            "", "\n".join(part["text"] for part in content if part.get("type") == "text"))
        missing = return_fields_missing(agent, text, tool_input.get("prompt") or "")
    except Exception:          # unreadable input or a fault here: the call goes on with no context
        return ""
    if not missing:
        return ""
    context = f"return without its fields: {agent} lacks {'; '.join(missing)}"
    return json.dumps({"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": context}})


if __name__ == "__main__":
    try:
        out = decide(sys.stdin.read())
    except Exception:
        out = ""
    if out:
        print(out)
