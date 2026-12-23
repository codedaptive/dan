# 2010: each repository declares its allowed layout, and Dan refuses files outside it

- **Status:** accepted, not built
- **Date:** 2026-12-23
- **Who decided:** Bob ordered the feature, through creator (dan-2x #2354, #2356). The designer wrote the design
  (Orc-Dan2x #2370).

## What changed in the spec
- **New: SPEC-repo-layout-2026-12-23.md.**
  - A repository declares its allowed layout in `layout.toml` at its root. The file has a `top` list and `[[root]]`
    places, each with globs by kind.
  - Only the orc zone changes it, as a workshop file.
  - Dan checks the paths a change adds: the zone guard at the write and after each Bash call, `tool-check` before the
    join (G1), the squash (G4) and the landing (G6).
  - Patrol reports drift daily, and `codeteam-land layout` prints it.
  - The walls and the layout are separate questions, and a path a change adds must pass both.

## Why
Moot's lanes put files and folders where they didn't belong, and Bob cleaned them up by hand. The walls say who may
change a path, but not whether the path should exist. A lane could fill its own folders with anything.

## What a user sees
- A new file outside the layout is refused at the write, and the refusal names the allowed places.
- A request, squash or batch that adds one fails its gate.
- The orchestrator gets a daily drift report.
- A repository with no `layout.toml` is not checked, and patrol says so.
