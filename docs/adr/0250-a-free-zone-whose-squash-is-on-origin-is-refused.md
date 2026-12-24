# 0250: A free zone whose squash is on origin is refused when no published zone is named

- **Status:** accepted. Built in shared at f56e9dd27.
- **Date:** 2026-12-24
- **Who decided:** the designer, on Coord-shared #50603 (shared's Q5, #263).

## What changed in the spec

zone/docs/SPEC.md, `move_zones` and `ZoneMove`. When the caller names no published zone, a free zone whose squash
origin already holds is left out of `ccwuji after-publish` and answered `"refused"` with
`zone <z>'s squash <c> is on origin: name it as the published zone`. The other zones move. `ZoneMove`'s `"refused"`
now also covers a refusal `move_zones` makes itself, before it calls ccwuji. A busy answer still leaves every zone
`"later"`.

## Why

- **ccwuji refuses the whole call.** ccwuji 1.3 refuses an after-publish that would `--move` a zone whose squash is
  already on origin, so before this one such zone stopped every other zone's move.
- **The caller names the published zone.** ADR 0239 already says a caller whose landing published a zone names it,
  also when its squash is on origin. `move_zones` does not guess which zone was published; it refuses that one zone,
  with text that says what to do, and moves the rest.
- **Land can see it.** Land's zone moves and the docs path pass no published zone, and now get a refusal they can act
  on instead of a failed call.
