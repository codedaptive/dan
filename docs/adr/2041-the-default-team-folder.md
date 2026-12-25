# 2041: the default team folder

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, answering Coord-runtime #8813 (order ypnwyyxn #7).

## What changed in the spec

- **team-contract.md** gains "The team folder": the manifest's `worktree_root`, or `~/devlop/team-<stem>` when it has
  none, where `<stem>` is the manifest's file name without `.toml`. One reader in `shared` gives it.
- **SPEC-deck-savings-2026-11-20.md, Team:** the default root was v1's `~/devlop/<product>-team`; it is now the folder
  team-contract.md gives.

## Why

- The documents and the code each gave two defaults: `team-<x>` (team-contract.md, shared's `landing_root`,
  `continue_tool`) and `<product>-team` (deck's SPEC, zone's SPEC, shared's `session_root`, `check_team`).
- Every live team's folder is `team-<name>`. The product name cannot be the key: `teams/codeteam-jj.toml` has product
  `dan` and lives in `team-codeteam-jj`.
- The house design rule puts the function in the lowest kit that covers its callers, once. Hooks, deck and land ask
  shared's reader instead of keeping their own copies.
- No live team moves: dan-2x sets `worktree_root`, and the default applies only to a manifest without one.

## Options not taken

- **`~/devlop/<product>-team`,** v1's default. It names no live team's folder, and two teams that share a product
  would share a folder.
