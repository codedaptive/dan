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
