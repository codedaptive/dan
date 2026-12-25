# 0158: a join removes its folder in the same step, and a cut builds from the zone's warm build

- **Status:** join half superseded by ADR 0257 amendment 1 (the join keeps the folder and the close removes it) and
  ADR 0262. Cut half accepted and partly built before this ADR: `wo-cut` clones the zone folder's `DerivedData` and
  `cargo-target`.
- **Date:** 2026-12-15
- **Who decided:** Bob, 2026-12-15 07:58, through creator #35013 (2): "Disk is workflow, not a sweeper: when a request
  joins, its folder and its build output are removed in the same step; builds start from the shared cache by APFS
  clone of the zone's warm build, not a cold build per folder. That is Dan's design to fix in land and zonetool
  (folder remove at join, clone-from-zone at cut)." Orc-Dan asked for the spec line (#35091).

## What changed in the spec
- **SPEC v5.5 §4 Stage 1 step 1:** a new bullet. A cut clones its zone folder's build output into the new folder
  (`clonefile(2)`) and never starts a cold build of its own. Where the volume cannot clone, the folder starts without
  that output.
- **SPEC v5.5 §5 Stage 2 step 4:** the folder's removal is part of the join, in the same step, never a later sweep.
  - When the removal fails, the join still stands. It prints `kept <wo>: <reason>; folder-remove <wo> removes it`
    and exits 6 (joined, folder kept).
  - The folder stays until `codeteam-land <manifest> folder-remove <wo>` removes it.
  - No ZIT run removes joined folders. This replaces zit's pass that removed the zone's joined folders a join had
    left behind.

## Why
- Disk belongs to the workflow: the step that ends a folder's use frees it. Zit's sweep left a joined folder in place
  until the zone's next passing ZIT run, so a zone whose ZIT kept failing kept every such folder.
- A failed removal now says so at the join, with the command that fixes it, instead of waiting for a sweep.
- A cold build per folder repeats work the zone folder has already done. A clone of the warm build costs no space
  until written.
