# 2014: a lock wait never ends, and logs one tool fault once it passes the team's deadline

- **Status:** accepted, not built
- **Date:** 2026-12-23
- **Who decided:** the designer, answering Coord-land (#2864) while porting Dan 1.x's zone folder restore (creator
  #2821). The rule is Dan 1.x's SPEC v5.5 §28 steps 3 and 5 (its ADR 0199 and the 1.x commits 36e47dbe8 and
  c7a2badbf).

## What changed in the spec
- **New: SPEC-branch-flow-v5.5 §29, "Lock waits and tool faults".**
  - A lock wait is never killed and never gives up. Once it passes `[land] lock_wait_deadline_s` (1800 s by
    default), it writes one tool-fault line naming the holder, and keeps waiting.
  - Tool faults go to the shared code-chi fault log, one line each, and are never test results.
- Only these two parts of Dan 1.x's §28 come over. Its other deadlines, which kill test runs and queue slots, are
  not part of Dan 2.x.

## Why
Dan 2.x's spec said that a lock wait has no deadline. A long wait therefore left no trace, so nobody could see a held
lock that was stalling a zone. Dan 1.x's port of the zone folder restore needs the deadline and the fault log, and
2.x had neither.

## What a user sees
- A wait longer than 30 minutes for a lock leaves one line in `~/.local/state/code-chi/tool-faults.log` naming who
  holds the lock. The wait itself still goes on to the end.
- A team can change the threshold with `[land] lock_wait_deadline_s`.
