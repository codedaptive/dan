# 0160: the moves by hand, `codeteam-land <manifest> zone-moves`

- **Status:** accepted. The verb is built on zone/land (`c5c4867b1`, request zone-moves-verb-2), not yet landed. Its
  guard for one run of moves at a time is not built yet; Orc-Dan orders it from land.
- **Date:** 2026-12-17
- **Who decided:** creator (#34322: "yes, land builds the zone-moves verb", on Orc-Dan #34292), carried into land's
  queue by Orc-Dan (#34946). Orc-Dan asked for the spec line (#35353, from land #35351).

## What changed in the spec
- **SPEC v5.5 §9, a new bullet after "One run of moves at a time":** when the base moved outside a publish the landing
  tool made, creator or the orchestrator runs §9 step 3's moves for every zone with `codeteam-land <manifest>
  zone-moves`.
  - It is a run of moves like a pass, and takes no landing lock.
  - It moves each zone as step 3 does: a zone whose replay conflicts is paused, and its coordinator told.
  - It prints `zone-moves: zone/<zone>: <decision>` for each zone.
  - It holds to "one run of moves at a time": one that finds a run going leaves it, moving no zone and writing
    nothing into the moves record.
  - Any other caller is refused, exit 5, by `CODETEAM_SESSION`, as the hotfix command checks its caller (§22 step 1).

## Why
- On 12-13 creator's `publish-hotfix` of `5893fa770` moved Dan's main outside the landing tool's publish, and nothing
  queued the zone moves: the landing tool had no Stage 6 move verb, and §22's `hotfix` command, which runs them, was
  not built (Orc-Dan #34292, land #34291). The zones stayed on the old base until a hand edit of the moves record let
  the next pass move them (creator #34322).
- The guard is not a new rule: §9 already allows one run of moves at a time, a publish's or a pass's, because a pass
  in another process once moved zones a publish's run was moving and wrote `later` over them. The verb is one more
  run of moves, so it needs the same guard.
