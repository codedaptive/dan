# 0286: A zone moves after a publish with its request folders open

- **Status:** decided; land builds it.
- **Date:** 2026-12-28
- **Who decided:** Bob, option (a), via creator #62826 (from Moot #62801; Orc-Dan's decision zone-move-open-folders).

## What changed in the spec (SPEC-branch-flow-v5.5 §9)

A zone's move after a publish no longer waits for its open request folders. The zone moves; each open folder stays
untouched, keeping its unjoined work, and is rebased onto the zone's newest commit at its next join (§5 step 2). A
clean rebase joins; a real conflict is shown at that join. Before, only a hotfix moved zones with folders open.

## Why

At Moot, 38 of 42 zones sat pinned after a publish, each waiting on an open folder. The squash and the rework already
leave folders in place and rebase them at join, so the move uses the same path and moves no folder under a lead.

## Options not taken

- **(b) move only zones whose folders sit at or below the pre-move tip:** still pins zones, for no safety the join
  rebase does not already give.
- **(c) keep the wait:** the pinning Moot reported.
