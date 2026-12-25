# 0220: zit runs every package of a kit: each root, then its direct children with a build file

- **Date:** 2026-12-23
- **Status:** accepted. Land's hotfix kit-swift-children (62f8945b8) carries it.
- **Who decided:** the designer, on Coord-land #47634 (Kong sev 1 on zone/docs/SPEC.md), from creator #47376 and
  Orc-Dan #47407.

## What changed in the spec

zone/docs/SPEC.md, "Kinds in zit and G9": `test_folders` lists each zone root holding a `Package.swift`,
`Cargo.toml` or `pyproject.toml`, followed by every direct child folder holding a git-tracked one, in name order,
once each. This replaces "each zone root of a two-port kit followed by its `rust/` crate". The name
`nested_crate_root` is removed, since no code defines it.

## Why

- **The old rule missed packages.** It knew one shape only: a Swift root with a `rust/` crate. A Swift kit whose
  child folders are packages of their own had their integration groups skipped at zit, so G4 passed without them.
- **Moot already works this way.** `scripts/zone-test-dirs` lists each root and its direct children with a build
  file. Dan takes the same rule, so a team moving from Moot's scripts sees the same set.
- **Bounded on purpose.** Only direct children, only git-tracked build files, and each folder once. Vendored or
  generated trees deeper down are not swept in, and an untracked scratch package adds nothing.
- The two-port case is the same as before: its `rust/` child holds a `Cargo.toml`.

## Option not taken

- **A recursive walk.** It would reach vendored and fixture packages, which are not the zone's integration groups.

## Amendment 1 (2026-12-25): any depth, less vendor and test fixture trees

- **Who decided:** the designer, on Orc-Dan's decision needed e845f152 (zit-kit-roots-depth, #53759), taking Orc's
  pick (a). It comes from Kong's sev 2 on shared's `dan.paths.kit_crates` (6a8b40e0c), which reaches any depth.
- **What changed (zone/docs/SPEC.md, "Kinds in zit and G9").**
  - A zone root's packages are every folder beneath it, at any depth, that holds a git-tracked `Package.swift`,
    `Cargo.toml` or `pyproject.toml`, listed parents first, each once.
  - A folder whose path below the zone root has a `vendor` component or a `Tests/Fixtures` pair is left out. Only
    the part below the root is read, as `kit_crates` is built (Coord-shared #53815, row kit-under-vendor): a root
    the manifest names under `vendor/` still lists its packages, because where the root sits is the manifest's
    choice and not the reader's to judge.
  - One reader in shared, `dan.paths.kit_crates`, lists them for every caller. It covers all three build file names,
    so land's repoint of `roots.py` loses no Python child package.
- **Why.**
  - The ADR's title is the rule: zit runs every package of a kit. The direct-children limit was a stand-in for
    keeping vendored and fixture trees out. `kit_crates` now leaves those out by name, so the stand-in only hides
    real packages. Moot's `<kit>/rust/schema-migrations` is a tracked crate with its own tests, and a G4 that skips
    it passes without them: the same gap this ADR was written to close.
  - One depth for every reader. A depth limit inside `kit_crates` (option b) would give zit and the reach two
    different answers about one kit's packages, or a flag to pick between them.
- **The cost, accepted.** When a nested crate is also a member of a Cargo workspace whose root is listed, its tests
  can run twice, once from each folder. That costs time, not correctness. A receipt or a matching fingerprint answers
  the second run where the team has one.
- **Option not taken.**
  - *(b) A depth limit in `kit_crates`.* It keeps the gap, and it splits one reader into two answers.
- **Note for shared.** Today `kit_crates` reads only `Cargo.toml` and `Package.swift`, while land's `_kit_crates`
  also reads `pyproject.toml`. The shared reader gains the third name before land repoints to it. Whether that comes
  as an argument or as the default is shared's call.
