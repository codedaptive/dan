# 0270: A covered work-order tree is not open work for the idle alarms

- **Status:** accepted. Loop built it in patrol-covered-agent-trees (3bc32246b), joining on shared's publish.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed covered-tree-not-open-work (9d9c5c09, #55042), taking
  the pick of loop and Orc, option (a).

## What changed in the spec

**SPEC-v2-idle-2026-11-28 §2.** A covered work-order tree is not open work for TEAM IDLE WITH WORK and NOT TAKEN UP.
A tree is covered when no ledger row names it, its checkout is clean, and it has commits of its own past its zone's
base whose patches are all on the zone. A covered tree whose record is queued or held still counts for NOT TAKEN UP.
The patrol lists covered trees as `covered, kept`. Covered never closes a request or removes a folder.

## Why

- **Counting a covered tree is a false alarm.** It holds no unsaved work and no commit the zone lacks, so telling
  the orchestrator hourly that the team idles with work sends it chasing nothing.
- **It stays in view.** The `covered, kept` line rides with the patrol, so a kept folder is still seen.
- **It is not a close.** ADR 0257 amendment 5 (Bob, via creator #54966) says patch equivalence alone never shows the
  work survived. Covered uses patches, so it is limited to silencing an alarm, and the close and removal keep their
  own full checks.

## Options not taken

- **(b) Drop that part and report covered trees as open work.** That keeps the false alarm.
