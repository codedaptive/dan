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

## Amendment 1 (2026-12-24): what the guard covers, and who writes the layout

- **Who decided:** the designer, on hooks #4796 (layout-guard as built).
- **What changed in the spec (SPEC-repo-layout §2, §3):**
  - NotebookEdit is checked at the write like Write, Edit and MultiEdit, since it creates files too.
  - Only the designer writes `layout.toml`, in an orc request. The orchestrator is a floor seat, and
    `orchestrator_owns` only keeps lanes out.
  - A rebased folder checks against the layout in its tree, which is the commit it was rebased onto.
  - Staff sessions (designer, docs, guard) get no write-time check. Their requests are checked at `tool-check`.
- **Why:** a tool that creates a file is a way in, whatever its name. A floor seat changing the layout is the floor
  changing a workshop file, which the charter forbids. The layout travels with the tree, so the tree is the truth.
  Staff requests still pass the same gate before the join, so nothing outside the layout enters.
- **What a user sees:** a notebook created outside the layout is refused. The orchestrator is refused a write to
  `layout.toml`.

## Amendment 2 (2026-12-24): SPEC v5.5 names the layout refusal as its one exception

- **Who decided:** the designer, on HoHoHo orc F2 (Director-Dan2x #6398 ranked it must-resolve). It rests on Bob's own
  order (creator #2354, 2026-12-23): "anything not listed is refused", checked "at save, join and land". That order
  came after METHOD-no-false-stops (2026-12-18).
- **What changed in the spec (SPEC v5.5):**
  - The tool-check passage that says a rule finding never refuses now names the declared layout as its one
    exception. A file outside the layout, or any file under an `output` glob, fails tool-check, and the join refuses it.
  - The fix-forward squash passage lists the layout among what stops a squash.
  - §8 step 1, "The layout check", says what happens to a refused squash at G6: it goes back to its zone as a merge conflict does, the coordinator
    gets one REQUEST naming the paths and the allowed places, and the batch goes on as after a conflict. That is what land's
    `refuse_landing_layout` already does.
- **Why:** the two specs disagreed. SPEC v5.5 said only a failing test or build stops work, and never mentioned the
  layout. Bob ordered the layout refused, so his later and more specific order governs, and v5.5 now says so.
