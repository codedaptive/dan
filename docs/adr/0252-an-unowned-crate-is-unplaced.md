# 0252: A crate no zone owns is unplaced, and the placed crates still reach

- **Status:** accepted. shared changes the row and `reach_answer`.
- **Date:** 2026-12-24
- **Who decided:** the designer, on Coord-shared #51059 (shared's crate-reach join, severity 1, with Kong).

## What changed in the spec

SPEC v5.5 §8 step 2, "An unplaced change never runs wide": a crate that a `Cargo.lock` or workspace `Cargo.toml`
change names, whose folder no zone owns (the root package at `.` included), is unplaced. The crates the script can
place still reach their kits, and the unowned crate is the unplaced cause, which takes the fault line and Orc's
`reach-answer` like any unplaced table.

## Why

- **The spec already said it for tables.** ADR 0188 says one unplaced table never drops the rest of its file's
  reach, and ADR 0181 says G7 runs the reach of everything the script can place. A crate the script cannot put on a
  kit is the same kind of pick it cannot make. Dropping every placed kit because of it leaves crates untested that
  the script did place.
- **It is never wide and never silent.** The unowned crate goes to Orc through the existing fault line and
  `reach-answer`, and G8 waits for that answer, so no reach publishes untested.
- **The text said "table".** shared's row read an unowned crate as outside that sentence, so the sentence now names
  it.
