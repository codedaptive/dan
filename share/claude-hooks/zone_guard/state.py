"""The zone guard's names rebound at runtime. Read and write them as attributes (`state.AGENT_ID`), never
copied with `from zone_guard.state import ...`, which would not see a rebind."""

# The lane's lane_walls.Walls, built on first use by lane_rule.
_WALLS = None
# The calling agent's id from the PreToolUse input, set by mode_pretool ("" for the session itself).
AGENT_ID = ""
# The current call's refused (path, kind), or None, set by decide: mode_pretool ends the refusal with ask_orc's
# sentence on how to get that path listed in team/guard-allow.toml.
ASK = None
# The inner commands of command substitutions judged so far for the current top-level command: check_command sets
# it to 0 when its outermost call starts, and judge_substitutions counts each one against its budget.
SUBSTITUTIONS_JUDGED = 0
