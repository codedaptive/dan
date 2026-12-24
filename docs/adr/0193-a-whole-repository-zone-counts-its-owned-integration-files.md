# 0193: A whole-repository zone counts the integration files its owns cover

- **Status:** accepted. It matches land's zit-integration-below-zone (f692d3e1d) as built.
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #44233, from land #44229). It reads ADR 0086's
  12-08 amendment (Bob, creator #26260: only integration-group test files count).

## What changed in the spec

**zone/docs/SPEC.md, G4's integration test files.** A zone whose scope is the whole repository (`.`, such as orc and
runtime) counts the integration test files inside the folders its `owns` lines cover.

## Why

"Below the zone" names no folder when the scope is the whole repository. Read literally, it would make orc count every
lane's integration files, or none at all. The `owns` lines are the zone's own walls, so they bound what it counts, and
orc's RITs still count.
