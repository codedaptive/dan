# 0282: One fixtures guard, and a reached lane always gets a step

- **Status:** accepted. Shared built the guard (c507984f7). Land built the reached-lane steps
  (ff-reached-lane-always-steps, ab8ae9cea..88b04fcc6).
- **Date:** 2026-12-26
- **Who decided:** the designer, on Orc-Dan's decision needed fixtures-root-scope (land #57955, Kong's two questions,
  Orc #57956, answered #57958), and on Coord-shared #57967 (answered #57968). Kong rated the spec text sev 1 without
  an ADR (#58068, #58162).

## What changed in the spec (zone/docs/SPEC.md)

1. **One fixtures guard.** Shared's `is_fixtures_path(parts)` is True when any path component equals `fixtures`, in
   any case. It is the only fixtures test: kit-crates (`paths/kit_crates.py`) and land's integration roots
   (`roots.py`) both call it. On every team, a folder under such a component is left out of the packages zit and G9
   run, even when it holds a manifest. `fixtures_helpers` is not matched, because the whole component must equal
   `fixtures`. This replaces kit-crates' adjacent `Tests/Fixtures` pair and land's lowercase check (the zit kinds
   paragraph).
2. **A reached lane always gets a step.** A lane that G7, recheck or zit reaches, with its kinds off and outside the
   roots, still gets its root step. Recheck fails a reached zone that has an integration test and no step. The text
   is land's at zone/docs/SPEC.md:2373-2376 and :2853.

## Why

- **One guard (house rule 1).** Two sites judged fixtures by two different rules, so one folder could be a crate to
  kit-crates and a fixture to land. A fixtures folder holds test inputs, not a package to prove, and the casing and
  the parent folder vary by language and by team.
- **No silent skip.** A lane that is reached is in the blast radius of the change. Skipping it because its kinds are
  off would report a pass for code nothing ran. The step runs, or recheck says why it could not.

## Options not taken

- **Keep the adjacent `Tests/Fixtures` pair for kit-crates** (shared's second option). That keeps two rules for one
  question, and it misses `fixtures` folders under other parents.
- **Skip a kinds-off lane outside the roots.** That is a silent pass for code the change reaches.
