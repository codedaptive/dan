#!/usr/bin/env python3
"""PreToolUse (global): a team session never changes the harness (Bob, 2026-10-30).

The harness is what runs the teams, not any team's product: codeteam itself, the agent catalog, each team's role
files, Claude home and v2 state, Claude Code's own settings, and herdr's config. Teams were spending their time
"fixing" it, and one session changed the global model for everything. This hook refuses a write there from any
session codeteam started (CODETEAM_MANIFEST set), except team-codeteam's, whose product the harness is.
Reads are fine unless a standalone `>`, `>>`, `&>` or `&>>` sends their output somewhere (Orc's ruling #10465).
Sessions outside codeteam (Bob's own) are never touched.

Covers Edit, Write, MultiEdit and NotebookEdit by path, and Bash commands that write into the harness: a redirect, or
a git archive's -o/--output, to a harness file; tee, cp, mv, rm, ln, sed -i... naming a harness path (a relative one
resolved where the command runs); a git commit/add/push/checkout/reset... run in a harness folder or given one as its
--git-dir, --work-tree or `-c core.worktree` (a relative core.worktree taken from the git directory, as git does:
the --git-dir value, or the one git discovers walking up from where it runs), whatever global options (-c,
--namespace, --no-pager...) come before the verb; a one-target ln run in a harness folder; and any part but git's
with a standalone `>` or `>>` (`&>` too; not a glued `2>` or `>file`), which makes the whole part a write: a harness
path among its words, or a harness folder it runs in (tar -x, curl -o). A write runs in its git command's
`-C <dir>` when given, else in the folder part_folders follows the command's `cd`s to (each cd taken to succeed;
one in a pipeline, a background list or after `cd X ||` moves nothing), else in the session's cwd. A redirect's write
target is checked in every part, one running codeteam's own tools included, whose other words are never read as
writes; git is judged by its own outputs.

Its helpers live beside this hook, one per file: segments.py (the command's parts; an `&` or `|` of a redirect
operator such as `2>&1` does not split), redirects.py (a part's words apart from its redirects, and the files those
write), command_words.py, part_folders.py, git_globals.py (git's global options: its -C values, the trees it works
on from --git-dir, --work-tree and -c core.worktree, where its verb sits, and the relative core.worktree values
given without --git-dir, which harness_guard/discovered_git_dir.py places) and git_folder.py. The helpers import
nothing from harness_guard/, so part_folders takes its HOME folder, and both part_folders and git_folder take its cwd
resolver, as arguments.
Its own code is in harness_guard/ beside it, one public symbol per file, private helpers beside it; each setting sits in config.py or beside the code that reads it.
"""
import os
import sys

sys.dont_write_bytecode = True          # no __pycache__ beside the hooks in production's checkout
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from harness_guard.main import main


if __name__ == "__main__":
    main()
