# 0188: Clean-gate readings, a crate reach and an exact folder removal

- **Status:** accepted.
  - Shared's dirty-folders check keeps its shallow look, and adds the unreadable-record path.
  - Land's `roots.py` narrows a root Cargo reach to the named crates' test roots.
  - Shared's `reach_answer` returns the placed kits beside the unplaced cause.
  - `remove_folder` stays as built (1a1ae1f42).
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #43912, #43932 and #43945, from shared #43749,
  #43806 and #43848, and Kong). Orc-Dan sent items 5 and 6 as questions for Bob. The spec settles them, as below, so
  they do not go to Bob.

## What changed in the spec

1. **SPEC v5.5 §29 step 3, presence is the test.** A landed, joined or retired request's folder still on disk is
   listed for being there. The check looks for build output only directly under it and under its named package roots.
   `make zone-clean` removes build output at any depth.
2. **SPEC v5.5 §29 step 3, an unreadable record.** It is a §28 tool fault: one fault line and a NOTE to its owner,
   with no silent pass and no stop. The check then lists any request folder on disk that no readable record accounts
   for, with the reason `unreadable-record`.
3. **SPEC v5.5 §8 step 2, crates, not zones.** A root `Cargo.toml` or `Cargo.lock` change reaches the test roots of
   the crates it names, and no other test root of their zones.
4. **SPEC v5.5 §8 step 2, the unplaced bullets.** One unplaced table never drops the placeable reach of its file. The
   answer carries both, so G7 runs what it can, and Orc rules on the rest.
5. **zone/docs/SPEC.md, `remove_folder`.** An exact identity or a named error:
   - an empty or malformed identity raises `ValueError`;
   - zero matches or several raise `JjError` naming the candidates;
   - a caller whose own record says the folder is gone treats zero matches as done.

## Why

- **Depth does not matter to the gate.** Step 2 removes every such folder, so its presence alone is the dirt, and a
  deep scan finds nothing presence has not already found. Bob's order names what counts as build output, not a
  depth.
- **§28 and §29 together.** Skipping an unreadable record counts missing evidence as a pass, which §28 step 1
  forbids. Refusing on it stops work on a tool fault, which §28 also forbids. Looking at the disk keeps both rules. A
  real leftover folder is still Bob's stop. A corrupt record whose folder is gone stops nothing.
- **ADR 0180 named crates.** Keeping every root of a reached zone ran tests the change cannot reach.
- **ADR 0181 said "everything it can place".** Dropping a file's placeable reach for one unplaced table left
  placeable kits untested until Orc answered.
- **§29 step 2 already asked for an exact identity.** "On any ambiguity it refuses before touching anything." A
  silent no-op on zero matches hid removals aimed at the wrong folder.
