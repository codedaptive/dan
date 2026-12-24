# 0180: what a `Cargo.lock` or workspace `Cargo.toml` change reaches

- **Status:** accepted. ADR 0181 replaces the wide run for a table the script cannot place: that change is unplaced,
  and Orc names its reach.
  - The `Cargo.lock` rule is built (`lib/dan/testsel/cargo.py`, `lib/dan/integration/reach_answer.py`, shared).
  - The workspace `Cargo.toml` rule is to be built: shared for the reach, land for G7 running what it selects.
  - Why Tao's dd714f12 ran a compile only is land's to trace.
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering creator #43212: "Treat missing coverage as a bug. Identify
  affected crates via base/tip dependency graph ... no silent full-width fallback").

## What changed in the spec

SPEC v5.5 §8 step 2 now exempts a workspace `Cargo.toml`, beside `Cargo.lock`, from "reaches no kit". It gains two
bullets:
- **A `Cargo.lock` change** reaches each workspace crate it changes, and each workspace crate that depends, directly
  or transitively in the tip's lock, on an external package it changes. Those crates' unit and integration tests
  run, and a compile alone is never the evidence for that reach.
- **A workspace `Cargo.toml` change** reaches the members that inherit a changed `[workspace.dependencies]` entry or
  `[workspace.package]` field. A table the script cannot place on members runs wide with one §28 fault line naming
  it.

## Why

- **The text lagged the code.** "The kits holding the crates it changes" reads as workspace crates only. An external
  pin moving changes no workspace crate, so the words gave no reach, while the code has walked the dependency graph
  since D486. The spec now says what the code does.
- **A workspace manifest reached nothing.** As a file in no zone's scope, a root `Cargo.toml` reached no kit. So a
  feature or version change in `[workspace.dependencies]` ran a compile alone. Creator treats that missing coverage
  as a bug, and it is one.
- **Wide only where the script cannot place the change, and never silent.** A profile, patch or lint table can
  change every crate's build, so narrowing it would be a guess. It runs wide, as an unreadable or deleted lock does
  (ADR 0172, ADR 0173), with a fault line that says why. This keeps Bob's D615, "never every kit", for every change
  the script can place.
