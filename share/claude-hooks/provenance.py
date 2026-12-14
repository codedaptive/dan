#!/usr/bin/env python3
"""Provenance trailers on every commit an agent makes, except in a Backporter session (Bob, 2026-10-31: "make sure
it always happens and the models don't cheat"). Mechanical: no agent writes or sees any of it.

PostToolUse Edit|Write|MultiEdit|NotebookEdit  records who edited which file: the agent type, its model (from its
    agent file) and the effort level Claude Code reports, in <git dir>/codeteam-provenance.jsonl. Prints nothing.
PreToolUse Bash, on a `git commit` outside a Backporter session  rewrites the command to add, for each distinct
    (agent, model, effort) that edited files still uncommitted in that worktree, the trailers
        Agent: <agent type>   Model: <model>   Effort: <level>
    plus `Worktree: <branch>` (codeteam's accept carries these into the squash, beside Request:).
PostToolUse Bash, after a `git commit`  drops the records of files that are no longer uncommitted.
The model can't skip it: the trailers are added to the command by Claude Code before it runs, and
`--no-verify` does not affect `--trailer`. Its code lives in provenance_hook/ beside it, one public function per file, private names beside it."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "lib"))

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from provenance_hook.main import main

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        sys.exit(0)   # never block work over provenance
