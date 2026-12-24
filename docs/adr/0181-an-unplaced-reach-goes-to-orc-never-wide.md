# 0181: a reach the landing cannot place goes to Orc and never runs wide

- **Status:** accepted. It replaces the wide runs in ADR 0172 (an unreadable `Cargo.lock`), ADR 0173 (a deleted
  `Cargo.lock`) and ADR 0180 (a workspace `Cargo.toml` table the script cannot place). Land's unpublished
  cargo-lock-unreadable-wide (91f3de9ba) and its ff-cargo-lock-deleted-wide change to match. Shared's
  cargo-toml-reach already returns `unplaced` with the table named (Orc-Dan #43274).
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan), answering creator #43271: "A logged full run still uses the same
  resources. Keep selection scoped and escalate unknowns to Orc pending resolution." The rule it applies is Bob's
  D615 (2026-11-21): "integration tests only the changed kit and the kits that touch it, never every kit".

## What changed in the spec

SPEC v5.5 §8 step 2 has a new bullet, "An unplaced change never runs wide". An unreadable lock, a deleted lock and an
unplaceable workspace table are each unplaced:
- G7 runs the reach the script can place.
- The landing writes one §28 fault line, and sends Orc one REQUEST naming the squash, the file and the table or
  cause.
- Orc names the kits that change reaches, or says it reaches none and why. The landing record keeps the answer, and
  those kits' tests run in the same G7.
- Only that batch's G8 waits for the answer.

## Why

- **The fault line did not make the wide run cheaper.** ADRs 0172, 0173 and 0180 chose a wide run with a fault line,
  so that an unclear reach would never skip tests. The line made the run visible but still spent a full run's
  machine time. Bob's D615 says "never every kit", and ccjin's guard (Bob, 12-20) stops a wide fallback before it
  runs. The three ADRs were the designer's and Orc-Dan's calls, not Bob's, so the designer replaces them.
- **Real coverage, scoped.** A person who knows the change can say in one line which kits a profile, patch or lint
  change reaches. The landing cannot. So Orc names it, and the tests that run are the ones that matter.
- **One small wait, not a stop.** A reach nobody tested must not publish, so that batch's G8 waits. Joins, squashes,
  cuts and other zones go on, and no work stops under ADR 0169. These cases are rare: an unreadable or deleted lock,
  or a profile, patch, lint or member-list change.
- **The join is not touched.** §5 step 2's wide run when ccting cannot answer is Bob's own house rule 3 (12-18,
  "Ting not ready: run wide"). This ADR does not change it.
