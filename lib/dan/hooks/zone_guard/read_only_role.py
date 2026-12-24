"""The agent key SPEC-branch-flow-v5.5 §8's read-only git rule reads for the running session or subagent."""
from dan.hooks.zone_guard.manifest_table import manifest_table


def read_only_role(ctx) -> str:
    """The hook event's agent_type; without one, a session's agent (lower-cased) from its [[assistants]] entry in the
    team manifest; else ""."""
    if ctx.state.AGENT_TYPE:
        return ctx.state.AGENT_TYPE
    assistants = manifest_table(ctx).get("assistants")
    if ctx.state.AGENT_ID or not ctx.LANE or not isinstance(assistants, list):
        return ""
    return next((str(a.get("agent", "")).lower() for a in assistants
                 if isinstance(a, dict) and a.get("name") == ctx.LANE), "")
