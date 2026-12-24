# 2016: three landing stops that were not a failing test or build are removed

- **Status:** accepted. It is built: port-1x-land (Orc-Dan2x #2811) ports the Dan 1.x code, which waits only on this
  spec and a Tao turn.
- **Date:** 2026-12-23
- **Who decided:** Bob's rule for Dan, METHOD-no-false-stops (2026-12-18, creator #36310): "Only a failing test or a
  failing build may stop work." Dan 1.x built these three under it. The designer confirmed them for Dan 2.x
  (Coord-land #3189).

## What changed in the spec
- **SPEC-branch-flow-v5.5 §5 step 1.** A rule finding of any kind passes tool-check as a warning and is counted; it
  never refuses the join (1.x b33e6c3f2). A report that contradicts its exit is a tool fault.
- **§5 step 2.** The join moves an old-base request folder onto the zone before proving it, and proves with `--base`
  set to the zone tip. tool-check measures from `merge-base HEAD zone/<zone>`, not from the stored `zone_boundary`
  (1.x 203908841).
- **§8 "When G7 has started" and the back-out.** A combined-tests started mark whose run is dead, has had its pid
  reused, or names no pid counts as absent. So it blocks neither an add nor a back-out, and `land-verdict` still
  reads the mark as recorded (1.x 8364a7a1f).

## Why
Each one stopped work for something that is neither a failing test nor a failing build:
- a form or code rule finding;
- a folder cut before the zone moved;
- a mark left by a combined-tests run that had died.

Bob's rule makes each of these a warning or a slower path, never a stop.

## What a user sees
- tool-check prints `tool-check: passes; rule findings warn`, and the join goes through.
- A request cut on an older zone tip joins after a move, instead of being refused.
- A killed combined-tests run no longer blocks the orchestrator's back-out or `land-change --all`.
