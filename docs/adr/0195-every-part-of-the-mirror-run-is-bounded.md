# 0195: every part of the mirror run is bounded

- **Status:** accepted, not built. Loop builds it (mirror-runs-bounded, Coord-loop #44808). The docs seat marks it
  built when it lands (SPEC v5.5 §26 step 4).
- **Date:** 2026-12-23
- **Who decided:** the designer, applying SPEC v5.5 §28 step 3 ("every wait and every run has a deadline", Bob's
  no-false-stops rule, ADR 0169) to the mirror. Coord-loop asked (#44808), after Orc-Dan's #44797 on the omega mirror
  incident.

## What changed in the spec

- **§25 step 3, the mirror, new bullet "Every part of the run is bounded."**
  - The mirror run is one Python job in the loop, not a shell string.
  - Each git push, each per-branch retry and the sweep runs as its own child through the loop's process adapter, with
    a deadline. A child past its deadline is killed with its process group.
  - The whole run has a budget.
  - The run holds one lock per repository and remote for its life. A run that finds the lock held skips that hour
    with one line.
  - The last-success record is written only after a push that completed.
  - An overrun is one fault line, `mirror-overrun`, never a stop.
- **§28 step 3, the defaults table, two new rows.**
  - Each child of the mirror run gets 20 minutes. Past it, its process group is killed and the run goes on to its
    next child.
  - The whole run gets `mirror_min`, 60 minutes by default. Past it, the running child is killed and the run ends
    with no success record.
  - A manifest value replaces either row, as for every row.

## Why

- The mirror ran its pushes and the per-branch fallback as a shell string under a detached `/bin/sh`
  (`lib/dan/program/mirror.py:9-16`, `PUSH_THEN_SWEEP`). The process adapter's deadline could not reach the git
  children, and the `exec`'d v1 `sweep-branches` had no bound at all.
- §28 step 3 already required a deadline for every run, so the question was only how to apply it.
- **Not chosen: a `timeout` wrapper on each git in the shell string.**
  - It needs `gtimeout` on macOS.
  - It cannot hold a budget for the whole run.
  - It leaves the sweep unbounded unless that is wrapped too.
- **The budget is `mirror_min`** so that a run ends before the next one is due. The lock covers the case where a run
  is still ending. A skip, not a wait, because the next forced push carries everything the skipped one would have.
- **20 minutes per child** is the value of §28's silence rows. A healthy push of about 100 branches to omega takes
  far less, so one hung push cannot eat the hour, and the per-branch retries still get their turn.
- **No success record after a partial or killed run,** so the audit's "backup behind, next push due" stays true and
  the loss is never hidden.
