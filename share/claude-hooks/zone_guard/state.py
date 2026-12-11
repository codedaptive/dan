"""The zone guard's names rebound at runtime. Read and write them as attributes (`state.AGENT_ID`), never
copied with `from zone_guard.state import ...`, which would not see a rebind."""

# The lane's lane_walls.Walls, built on first use by lane_rule.
_WALLS = None
# The team's parsed manifest TOML, read on first use by team_manifest ({} when it cannot be read).
_MANIFEST = None
# The calling agent's id from the PreToolUse input, set by mode_pretool ("" for the session itself).
AGENT_ID = ""
# The current call's refused (path, kind), or None, set by decide: mode_pretool ends the refusal with ask_orc's
# sentence on how to get that path listed in team/guard-allow.toml.
ASK = None
# The inner commands of command substitutions judged so far for the current top-level command: check_command sets
# it to 0 when its outermost call starts, and judge_substitutions counts each one against its budget.
SUBSTITUTIONS_JUDGED = 0
# How many inner_git re-feeds of a runner's argument are being judged now: _refeed raises it around its check_command
# call (not for an argument holding inner_git's _GROUP) and lowers it after, so nesting counts up; while it is set,
# check_command_word does not refuse inner_git's INPUT as a command word, but placeholder_program refuses a segment
# INPUT leads with any other word after it (`{} branch -D zone/b`), holding it at 0 while it asks check_command_word
# for that refusal.
REFEED = 0
