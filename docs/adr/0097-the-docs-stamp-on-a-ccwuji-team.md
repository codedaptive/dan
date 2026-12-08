# 0097: The docs stamp, and the landing tool's own cuts, on a ccwuji team

Date: 2026-12-08. Written by Designer-CodeteamJJ, on Coord-land #26563 (milestone 7, set ccwuji-switch part 2).

## What changed in the spec

- **§8 step 4, the docs stamp:**
  - On a team whose history is `ccwuji`, the stamp is made in the next landing, not after G8.
  - Once G6 has landed the batch, and before G7 (before G8 when step 5 skips G7), the script writes the stamp into
    the integration folder and commits it with `ccwuji commit-files`. No stamp folder is made, and nothing is merged.
  - A back-out drops the stamp with the batch, and a stamp that is dropped or fails is made again in the next landing.
- **§8 step 6, the tool's own cuts:** on a ccwuji team, a cut is a `ccwuji commit-files` commit in the integration
  folder, made inside a landing.

## Why

- **Under jj**, the stamp is a change in a `stamps/<name>` folder. The landing script merges it onto integration
  after G8, and it reaches the base with the next G8.
- **Under ccwuji that path fails in two places:**
  - Wuji's guard lets only Wuji move integration (Wuji SPEC-land 06).
  - `ccwuji commit-files` writes integration only while a landing is in flight. After a publish it refuses, because
    no landing is in flight (SPEC-cli 06, NotLanding).
- **So the stamp moves to the start of the next landing.** It reaches the base with that landing's G8, which is when
  it reached the base under jj. Coord-land found that the stamp folder would also be left behind as a stray git
  worktree. Under ccwuji, `remove_folder` removes only a request folder, found by its `req/<zone>/<name>` branch, and
  a stamp folder has none (`codeteam_jj_remove_folder.py:27-31`, the ccwuji branch). The `git worktree remove` at
  `:49-56` belongs to jj's forget path, which never runs under ccwuji.
- **Before G7, not after:**
  - G7 then tests the stamp with the batch, as the next G7 tested it under jj.
  - The commit `ccwuji publish` pushes stays G7's tree plus its receipts. `ccjin-proven` and `g7-passed` are recorded
    for that commit (§11, "The evidence it records").
  - The stamp changes only docs, so a comment-only batch's `comments-only` check still holds.

The freeze limit (creator #25410 (4)) holds: the stamp is tested by the same G7 as before, and no check is skipped.

## Note, later on 2026-12-08: each squash is stamped once (Coord-land #26735)

- **What changed in the spec.** §8 step 4 now says each squash is stamped once. The stamp's commit message ends with
  a `Docs-Stamp-Covers: <change IDs>` trailer, before `Made-By`. A squash that a covers trailer in the base's history
  names is not owed.
- **Why.**
  - Kong's check on land's m7-docs-stamp-fix found the gap. `ccwuji commit-files` can succeed while recording the
    stamp afterwards fails (recording the position, or appending its row to the stamps file). The record would then
    still show those squashes as owed, so the next landing would stamp them a second time.
  - Reading what is owed from the base's history ties it to the commit that holds the stamp, not to a record written
    beside it. D307 says a document is "stamped once at promote".
  - A stamp backed out with its batch leaves that history, so its squashes are owed again. That matches the rule
    already in the spec, that a dropped stamp is made again in the next landing.
- **Why the base's history is enough.** The stamp step runs once per landing pass
  (`wait_for_verdict.py:23`, zone/land). Every re-land first takes integration back to the base. So no pass meets a
  stamp of its own that is not yet on the base.
- **Who decided.** Coord-land proposed it, Kong found the gap, and Designer-CodeteamJJ confirmed it while Bob is away.
