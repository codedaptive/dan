"""The bake-off exception to agent-effort-guard: which start keeps its model, and its log row."""
# Run by hand through its `#!/usr/bin/env python3` shebang, the hook may meet a python3 older than `str | None`.
from __future__ import annotations

# The one agent a bake-off may start with a chosen model (S-8).
BAKEOFF_AGENT = "bakeoff-worker"


def is_bakeoff(tool_input: dict) -> bool:
    return tool_input.get("subagent_type") == BAKEOFF_AGENT


def bakeoff_row(tool_input: dict, session: str | None, t: str) -> dict:
    return {"t": t, "session": session, "agent": BAKEOFF_AGENT,
            "description": tool_input.get("description"),
            "model": tool_input.get("model") or "no model given", "action": "kept"}
