#!/usr/bin/env python3
"""PreToolUse hook on Agent|Task (roster v3).

A parent may not set `effort` or `model` when it starts a subagent: the agent file sets both,
from roster.md (direct mode) or the proxy alias (alias mode). The hook drops the fields and lets
the call through (updatedInput) rather than refusing it: a refusal made the lead retry, and auto
mode's classifier read the retry as a way around a block and denied it.

One exception (S-8, R-30): `bakeoff-worker` keeps the model it is given, and an effort of medium,
high or xhigh, so a bake-off can choose both; any other effort is dropped and its model kept.
Every bake-off start is logged, with or without a model or effort.

Each drop and each bake-off start is a row in $CODETEAM_HOME/scratchpad/usage/agent-effort-guard.log,
or under the repo holding this hook when CODETEAM_HOME is unset (read by the analysis).

The code is in the agent_effort_guard package beside this file, one public symbol per file (bakeoff_rules.py is the guarded import of effort_guard_bakeoff with its fallback; config.py holds the settings).
"""
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
from agent_effort_guard.main import main


if __name__ == "__main__":
    sys.exit(main())
