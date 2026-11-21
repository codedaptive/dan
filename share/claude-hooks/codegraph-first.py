#!/usr/bin/env python3
"""PreToolUse hook on Bash: a search for a code symbol asks CodeGraph first (Bob, 2026-11-05).

Measured 11-04 to 11-05 on moot and tessera: the same roles with the same instructions used CodeGraph for 80-83% of
their lookups on GPT models and 2-11% on Claude models, which used rg and grep instead. A text match is not a call
edge, and every match is followed by file reads; CodeGraph answers with the enclosing symbol, real callers and the
source. So when an agent's own command is rg or grep for something that looks like a code symbol, in code, this
hook stops it once with the CodeGraph command that answers the same question.

It is not a wall. rg stays the tool for prose, docs, config, logs and string literals, and those searches pass
untouched. After asking CodeGraph, an agent that still needs rg (a string, a generated file, something the index
cannot see) adds the marker `# codegraph-checked: <why>` at the end of the same command and it runs.

A hook, not an rg wrapper on PATH: it sees only the agent's own commands, so scripts and make recipes that call rg
are never affected. Any error inside it allows the call. Log: ~/.codegraph/codegraph-first.log (one line per stop
and per marker, for measuring). Its code lives in codegraph_first/ beside this file, one public symbol per file, private helpers beside it; each setting sits in config.py or beside the code that reads it."""
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
from codegraph_first.main import main


if __name__ == "__main__":
    sys.exit(main())
