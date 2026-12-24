# 0224: a zone-test's gate and scope follow DIR's nearest package root

- **Date:** 2026-12-24
- **Status:** accepted. zonetool's hotfix package-of-pyproject (6838aa663) carries it. The marker list is owed a
  single home (below).
- **Who decided:** creator's call #47966 on the Moot 1.1.8 blocker (AriaMcpKit/Catalog, record abe08cc17ef9). The
  designer folds it into the spec on Orc-Dan #48105 (zonetool #48088).

## What changed in the spec

`zone/docs/SPEC.md`:
- the `result` row's integration and validation gate reads the `Package.swift` of DIR's nearest root,
  `read_scope_root`. That root is the nearest folder at or above DIR, below the worktree root, holding a
  `Package.swift`, `Cargo.toml` or `pyproject.toml`. With no such folder, the worktree's own `Package.swift` counts,
  as before. A nearest root with no `Package.swift` has no gate, and never takes its parent's;
- the `--scope DIR` rule reads what DIR's tests can touch from the same root. So a `pyproject.toml` child of a Swift
  package is its own scope, with its own record freshness. The cargo and Swift routes keep `package_of`.

## Why

- **The parent's gate judged the wrong tests.** `package_of` saw only `Package.swift` and `Cargo.toml`, so a Python
  project inside a Swift package was gated by the Swift package's integration targets, which are not its tests.
  That blocked Moot's 1.1.8 release.
- **The scope had the same fault.** The child's scope and record freshness were the Swift package's, not its own
  folder's.

## Owed: one home for the marker list

The hotfix keeps its own tuple of package markers, because `layers.py` lets zone reach neither hooks' list nor
landing's (the commit's `Chose:` line). So the list of the files that mark a package root now exists in three
places. ADR 0220's zit folders read the same three names. That breaks house design rule 1: the list belongs once,
in the lowest lib that zone, hooks and landing all reach. The orchestrator runs that move as a planned conversion
order. Until then, a change to the markers must change all three copies.
