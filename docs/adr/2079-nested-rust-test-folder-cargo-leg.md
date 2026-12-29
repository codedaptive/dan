# 2079. A nested Rust test folder plans one cargo leg for its package

- Date: 2026-12-28
- Decided by: Bob approved the correction (creator #18642); Designer-Dan2x ruled the leg contract on Orc-Dan2x
  #18652 (zonetool preflight RED #18650).

## What changed in the spec

zone/docs/SPEC.md, after `root_plan`: an owned nested folder under a Cargo package plans `('cargo', <package root>,
[targets])`; the package is the nearest `Cargo.toml` above it by layout; targets are the test targets whose source is
under the folder, else `--tests`; one leg per package; it runs through `bin/cargo` as `zone-test-one` already runs a
crate root; land treats the leg as its package root.

## Why

The zone plan had no cargo leg and the spec covered only a crate root, so an owned nested Rust test folder was
either missed or ran its whole package. `bin/cargo` is what the existing `zone-test-one` target already uses for a
crate, so this stays within Bob's "existing scoped Make targets".

## Amendment 1 (2026-12-28, Orc-Dan2x #18655, land #18651)

Land's interface is `make zone-test-one DIR=<nested folder>`; the cargo leg is zone-tool's implementation of it.
`root_plan` answers the nested folder as a package (`whole` true), and land drops the nested step when the enclosing
crate is selected, so there is no duplicate run.

## Amendment 2 (2026-12-28, Director-Dan2x #18702, zonetool general:11125)

The no-target case follows Bob's constraint (#18643: no unrelated siblings), which governs over the "else `--tests`"
in the first text and in decision 10b1d704: an owned nested folder with no test target of its own gets no leg and is
reported empty. `--tests` would run every integration target in the package, siblings included.

## Amendment 3 (2026-12-29, Designer-Dan2x; fix-forward tpvsspxs#1)

Zone SPEC 'Nested Rust landing roots' now states how Land's `cargo_package` finds the package, as built: `package_of` over Cargo manifests only, the worktree root allowed, a git-tracked `pyproject.toml` child as a boundary; the package must be a real Cargo package (`is_cargo_package`, so a virtual workspace is excluded); a folder holding `Package.swift` is never nested. The earlier text said the manifest was not parsed.
