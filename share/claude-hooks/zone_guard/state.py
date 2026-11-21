"""The zone guard's names rebound at runtime. Read and write them as attributes (`state.AGENT_ID`), never
copied with `from zone_guard.state import ...`, which would not see a rebind."""

# The lane's lane_walls.Walls, built on first use by lane_rule.
_WALLS = None
# The calling agent's id from the PreToolUse input, set by mode_pretool ("" for the session itself).
AGENT_ID = ""
