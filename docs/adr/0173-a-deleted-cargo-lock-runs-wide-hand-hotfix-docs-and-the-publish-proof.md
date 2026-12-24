# 0173: a deleted Cargo.lock runs wide, a hand hotfix's docs, and the publish proof

- **Status:** accepted. The deleted lock is ordered (land's ff-cargo-lock-deleted-wide, Orc-Dan #42645); the docs
  jobs and the stamp owing are land's answer to #42859; the publish proof is the code as built. ADR 0181 replaces the
  deleted lock's wide run: the change is unplaced, and Orc names its reach.
- **Date:** 2026-12-22
- **Who decided:** Orc-Dan for the deleted lock, taking Kong's recommendation (Orc-Dan #42645, #42980; land #42971).
  The designer for the docs answer (Designer-Dan #42864, on Coord-land #42859). The publish proof is land's report of
  the code (land #42850).

## What changed in the spec

SPEC v5.5:
- **§8 step 2.** A `Cargo.lock` present at the base and gone at the tip, while the tree still holds crates, runs the
  reach wide with one §28 fault line, never no reach.
- **§8 step 4, the docs stamp.** A hotfix's published row is owed the stamp, named in `Docs-Stamp-Covers` by its
  change ID (`Wuji-Change-Id`, else the commit sha). The docs seat's own commits and the tool's own cuts owe nothing.
- **§26 step 1.** A squash `accept-positions` records with its trailers queues one docs job, as a hotfix does.

zone/docs/SPEC.md:
- **`setup_repo`.** `--require-publish` lists all four evidence names on every team. On a Jin team G8 names
  `g7-no-new-failure`, else `ccjin-proven` when Jin proved G7 on the tip, else `g7-passed` only from a `by-hand-g7`
  record on the tip that names the tool fault and its output file. The old line tied `g7-passed` to `runs_ccjin`.

## Why

- **No false greens.** §8 step 2 lets a tree with no lock reach no kit only because such a tree holds no Rust. A
  batch that deletes the lock and keeps its crates still holds Rust, and with no lock the script cannot say which
  crates changed, so no reach would skip their tests. A pick the script cannot make runs wide (§5 step 2).
- **One route to the docs.** A hand hotfix changes the base like any publish, so its docs are owed like any publish's.
  Skipping it would leave the docs behind code nobody re-documents.
- **The spec follows the code.** The stale `setup_repo` line named a condition the code no longer reads.

## Left open, for the next fold

ADR 0172's open list stands, less the G8 by-hand line.
