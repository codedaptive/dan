#!/usr/bin/env python3
"""PreToolUse hook on Agent|Task (roster v3).

A parent may not set `effort` or `model` when it starts a subagent: the agent file sets both,
from roster.md (direct mode) or the proxy alias (alias mode). The hook drops the fields and lets
the call through (updatedInput) rather than refusing the call for them: a refusal made the lead
retry, and auto mode's classifier read the retry as a way around a block and denied it.

It does refuse one start: a seat's own Agent or Task call while the loop's restart mark
(restart_pending) stands on that seat (SPEC v5.5 §9 step 9). The seat starts no new lead; its running
leads go on, and their own calls (which carry agent_id) pass. The reason says not to retry. The
check is in the restart_refuse package beside this file.

One exception (S-8, R-30): `bakeoff-worker` keeps the model it is given, and an effort of medium,
high or xhigh, so a bake-off can choose both; any other effort is dropped and its model kept.
Each bake-off start the hook lets through is logged, with or without a model or effort.

Each drop and each allowed bake-off start is a row in $CODETEAM_HOME/scratchpad/usage/agent-effort-guard.log,
or under the repo holding this hook when CODETEAM_HOME is unset (read by the analysis); a refused start writes no row.

The code is in the agent_effort_guard package beside this file, one public symbol per file (bakeoff_rules.py is the guarded import of effort_guard_bakeoff with its fallback; config.py holds the settings), and the restart_refuse package beside it (refusal.py builds the deny reason; seat_mark.py reads the seat's restart mark).
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

from agent_effort_guard.main import main


if __name__ == "__main__":
    sys.exit(main())
