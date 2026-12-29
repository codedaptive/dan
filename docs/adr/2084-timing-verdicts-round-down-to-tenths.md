# ADR 2084: Timing verdicts round down to tenths

- Date: 2026-12-29
- Decided by: Bob (creator #20706, Director #20710), written by Designer-Dan2x (Orc #20711)

## Change

SPEC-time-limits §5: elapsed seconds are rounded down to whole tenths before any timing report or comparison
with a target; raw diagnostics keep the unrounded value.

## Why

Bob's standing Code Chi timing rule: a measurement such as 2.009 s should count as 2.0 s and pass a 2.0 s target.
It changes timing verdicts only: no new tests and no release holds.
