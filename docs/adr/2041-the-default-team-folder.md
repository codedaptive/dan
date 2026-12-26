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

## Amendment 1 (2026-12-25): the stem comes from the resolved manifest

- **Who decided:** the designer, on Kong's check of hooks' ff-hand-step-valueerror as Orc #10290 brought it, taking
  Orc's and Kong's pick.
- **What changed in the spec:** team-contract.md "The team folder" takes `<stem>` from the manifest's file name after
  symlinks are resolved, not from the path the caller was given.
- **Why:** one manifest file is one team. When a symlink's name differs from its target's, the given-path rule would
  give that one team two folders, depending on which path a tool was handed. Runtime's `Team`, loop's `team_hook` and
  `seat_of_sid`, and hooks' `team_folder.py` already resolve first, so the code agrees and the text follows it.
- **Option not taken:** the file name of the path as given. It would need three zones to change one line each, and it
  would let one team's tools disagree about its folder.

## Amendment 2 (2026-12-25): an empty worktree_root counts as absent

- **Who decided:** the designer, on Kong #10514 as Orc #10516 brought it, taking Orc's pick (a).
- **What changed in the spec:** team-contract.md "The team folder" says a `worktree_root` that is empty, only blank,
  or not a string counts as absent, so the team folder is `~/devlop/team-<stem>`. The non-string case is shared's
  `Chose:` in ff-empty-worktree-root (1d5016a14), which Kong cleared on the condition that this text names it, as
  Orc #10641 brought it.
- **Why:** the text named only a set value and a missing one, and three zones read the empty one three ways: shared's
  `session_root` returned `''`, runtime joined it into a folder relative to the working directory, and hooks gave no
  folder. A folder relative to the working directory puts one team's records in different places depending on where a
  tool starts. An empty value names no folder, and neither does a number, a boolean or a table, so the default is
  what it plainly means. Shared's one reader applies
  the rule, and every other caller asks that reader.
- **Option not taken:** refuse an empty `worktree_root` when the manifest loads. It would stop a team over a value
  whose meaning is plain, and the default already gives the right folder.
