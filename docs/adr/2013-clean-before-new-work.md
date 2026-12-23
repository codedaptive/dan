# 2013: Dan cleans each finished request's folder and refuses new work while an earlier one is dirty

- **Status:** accepted, not built
- **Date:** 2026-12-23
- **Who decided:** Bob ordered it for Dan 1.x (creator #43321). Creator carried it over to Dan 2.x (dan-2x #2738).
  The designer ported the text.

## What changed in the spec
- **New: SPEC-branch-flow-v5.5 §28, "Clean before new work".** This is Dan 1.x's §29 (its ADRs 0182, 0183, 0186
  and 0188):
  - `make zone-clean` runs when a request joins, lands or is retired, and then its folder is removed;
  - `wo-cut`, the landing and a lead's start refuse while an earlier finished request's folder is still on disk or
    holds build output, unless a ledger line keeps it on purpose;
  - zone folders are cleaned after each zone integration test run and each combined integration test run.
- **§5 step 4:** the join's removal of the folder is part of the join, never a later sweep. If the removal fails,
  the join still stands and exits 6 (Dan 1.x ADR 0158).
- **SPEC-build-output-clean §1 and §2:** updated to point to §28. A publication still cleans nothing (ADR 0039).
- **§27 step 6:** Dan 1.x makes the wording fix and Dan 2.x ports it, as for this section.
- Disk use per team stays a separate order.

## Why
Finished request folders and their build output piled up on disk, and nothing stopped new work while they did.

## What a user sees
- A joined, landed or retired request's folder is gone at once.
- A new cut, landing or lead start is refused while any earlier folder is dirty. The refusal names the folders and
  the command that cleans them.
- A `kept:` ledger line keeps a folder on purpose, and patrol lists those lines each day.
