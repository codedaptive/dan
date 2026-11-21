"""The bake-off exception to agent-effort-guard: which start keeps its model and effort, and its log row."""
# Kept whole (several public names in one file, Orc ruling on the hooks conversion): zone/docs/INTERFACE.md:980 names this
# file's path as the home of BAKEOFF_AGENT, so the path is an interface name and the conversion keeps names.
# The harness runs the hook with `/opt/homebrew/bin/python3` (Python 3.11+), where `str | None` already works; this import keeps annotations unevaluated.
from __future__ import annotations

# The one agent a bake-off may start with a chosen model and effort (S-8).
BAKEOFF_AGENT = "bakeoff-worker"
# The efforts a bake-off may set (R-30); compared case-sensitively, any other value is dropped.
BAKEOFF_EFFORTS = ("medium", "high", "xhigh")


def is_bakeoff(tool_input: dict) -> bool:
    return tool_input.get("subagent_type") == BAKEOFF_AGENT


def bakeoff_effort(tool_input: dict) -> str:
    """"none" when no effort is given, "kept" when it is one of BAKEOFF_EFFORTS, else "dropped"."""
    effort = tool_input.get("effort")
    if effort in (None, ""):
        return "none"
    return "kept" if effort in BAKEOFF_EFFORTS else "dropped"


def bakeoff_row(tool_input: dict, session: str | None, t: str) -> dict:
    effort_action = bakeoff_effort(tool_input)
    return {"t": t, "session": session, "agent": BAKEOFF_AGENT,
            "description": tool_input.get("description"),
            "model": tool_input.get("model") or "no model given", "action": "kept",
            "effort": "no effort given" if effort_action == "none" else tool_input["effort"],
            "effort_action": effort_action}
