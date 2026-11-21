#!/usr/bin/env python3
"""Effort modes for the sessions Bob hands control to (repo-designer, repo-orchestrator), 2026-10-31.

Bob turns a session's effort up or down with /effort; each (role, model family, level) has a mode with its own
instructions in the team's effort ladders (catalog v4 -> team/claude/hooks/effort-ladders.json). This hook:
  SessionStart       gives the launch level's mode (from CODETEAM_EFFORT / CODETEAM_MODEL, set by codeteam).
  UserPromptSubmit   reminds the session of its current mode and its end-of-turn tag (cheap, no extra turn).
  Stop               sees the effort level actually in use; when it changed since the last mode it gave, it
                     holds the stop once and hands over the new mode, which replaces the earlier one.
Only roles and model families that have a ladder are touched; for anything else the hook does nothing.
Usage (settings.json): effort-mode.py   (reads the hook event from stdin)
The code is in the effort_mode package beside this file, one public symbol per file, private helpers beside it; each setting sits in config.py or beside the code that reads it."""
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
from effort_mode.main import main

if __name__ == "__main__":
    sys.exit(main())
