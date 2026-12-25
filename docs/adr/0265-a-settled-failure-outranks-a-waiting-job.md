# 0265: In a zone-test-one fan-out, a settled failure outranks a job still waiting

- **Status:** accepted. Zonetool builds it (Coord-zonetool #54031, Kong sev 2 at zone/zone.mk:82). Until then the
  lead keeps first-non-zero-in-order and fixes only the sev 1 (a settled parent's verdict is its exit).
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed 2b480496 (fanout-exit-fail-vs-waiting, #54034),
  taking zonetool's pick (a) and widening it from FAIL to every settled non-zero exit.

## What changed in the spec

zone/docs/SPEC.md, the zone.mk paragraph, gains the fan-out exit rule:

- The exit comes from the parent's job and each crate's job, in that order.
- A settled non-zero exit (1, 3 or 8) outranks a job still waiting (4). make takes the first settled non-zero exit in
  order. A waiting 4 is the exit only when nothing settled non-zero.
- A settled parent's verdict is its own exit.
- Every `WAITING: zone-tool job wait <ticket>` line still prints, last.

## Why

- **A known failure is actionable now, and a wait is not.** Exit 4 tells the caller to come back later. A caller that
  gets 4 while a crate has already failed waits for nothing and only then learns of the failure. With the FAIL's exit,
  the caller can start the fix at once, and the WAITING lines still name the jobs to collect.
- **It matches ccjin's ordering.** ccjin's exit codes put a failed check (1) ahead of every check that was not proven
  (3, 4, 5, 6). The fan-out follows the same order, so a caller reads both tools the same way.
- **Widened to every settled non-zero exit.** A broken job (3) or a no-check answer (8) is settled too, and the same
  reasoning holds. Naming FAIL alone would leave the next pair open.
- **Neither 1 nor 4 is a pass** (SPEC v5.5 §1: missing evidence never counts as a pass). This chooses only which
  non-pass the caller sees first.

## Option not taken

- **(b) The first non-zero exit in order.** Whether the caller learns of a settled failure would then depend on crate
  order: a waiting parent would hide a failed crate behind it.
