# 0076: A zone's move waits while a running landing holds its squash

- **Date:** 2026-12-03
- **Who decided:**
  - Coord-land asked for the line, with its pick (#24755).
  - Orc-Codeteam-jj recommended it (#24756).
  - The designer wrote the lines. Land builds it.
- **What changed in the spec:** SPEC-branch-flow-v5.5, three places.
  - **§9 step 3** gets a third wait beside the ZIT run and the open request folders. A zone with a squash that a running
    landing holds is moved when that landing lets it go. The landing holds the squash from G6, when it takes the squash
    into its batch on integration, until the squash publishes at G8 or leaves the landing: sent back, withdrawn, or
    failed by `land-verdict`. The wait is not a refusal: the move stays in the moves record and is tried again at each
    pass.
  - **§9's opening paragraph** lists the same three waits.
  - **§22 step 5** applies the wait to a hotfix's moves too. The landing there is the one the hotfix sends back to G6
    (§22 step 2).
  - §7 step 4's approval rule is unchanged.
- **Why:**
  - **What happened.** At 09:23 on 12-03 the zone moves after the 51b98386 publish ran while Nagatha's next landing
    was on integration. Since 12-01 the moves hold no landing lock (Bob, creator #22757 (c)).
  - **Two copies.** The move rewrote runtime's squash `nmkpuozn` onto the new main. The landing's merge still had the
    approved copy, 6e589e4c, as its parent, so jj held two copies of the change.
  - **The abandon.** jj's hint said to abandon the stale copy. Doing so rebased the landing commit and emptied it. The
    v5.5 guard then stopped the queue, because integration had moved outside the tool (codeteam #24737). Runtime
    reverted the operation (runtime #24738).
  - **What a squash is.** A squash in a landing belongs to that landing (§22 step 2 already says so for a hotfix).
    Leaving it where it is until the landing ends costs the zone nothing. Its newer work reaches the new origin at the
    next pass.
- **Not chosen:**
  - **Taking the landing lock for the moves again.** Bob ruled on 12-01 that a move never waits for a landing and the
    next landing never waits for a move. This wait covers only the zone whose squash the landing holds.
  - **Moving only the zone's commits above the squash.** Those commits are built on the squash. Moved onto the new
    origin without it, they would lack its changes until it publishes.
