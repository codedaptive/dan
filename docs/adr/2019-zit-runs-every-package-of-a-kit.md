# 2019: zit runs every package of a kit: each root, then its direct children with a build file

- **Status:** accepted. Land's swift-child-roots (3caeb5f36) carries it, a port of Dan 1.x 62f8945b8.
- **Date:** 2026-12-23
- **Who decided:** the designer, on Coord-land #4240 (Kong's check on swift-child-roots), porting Dan 1.x ADR 0220
  (creator #4096 named the LatticeLib gap in both versions).

## What changed in the spec

zone/docs/SPEC.md, "Kinds in zit and G9": `test_folders` lists each zone root holding a `Package.swift`,
`Cargo.toml` or `pyproject.toml`, followed by every direct child folder holding a git-tracked one, in name order,
once each. Deeper folders, untracked build files and `skip_tests` children stay out. This replaces "each zone root of
a two-port kit followed by its `rust/` crate". The name `nested_crate_root` is removed, since no code defines it.
The docs seat rewrites zone/docs/SPEC.md:2352-2354 after land's squash publishes (SPEC v5.5 §26), from land's
handed-back wording.

## Why

- **The old rule missed packages.** It knew one shape only: a Swift root with a `rust/` crate. A child Swift package
  such as LatticeLib's `swift-providers` was never its own test root, so its integration groups were skipped at zit
  and G4 passed without them.
- **Dan 1.x and Moot already work this way.** 1.x ADR 0220 took Moot's `scripts/zone-test-dirs` rule; 2.x takes the
  same one, so a team moving between them sees the same set.
- **Bounded on purpose.** Only direct children, only git-tracked build files, and each folder once. Vendored or
  generated trees deeper down are not swept in, and an untracked scratch package adds nothing.
- The two-port case is the same as before: its `rust/` child holds a `Cargo.toml`.

## Option not taken

- **A recursive walk.** It would reach vendored and fixture packages, which are not the zone's integration groups.
