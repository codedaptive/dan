# 0078: G6 and a zone's move meet under a per-zone landing-hold lock

- **Date:** 2026-12-03
- **Who decided:**
  - Kong rated a severity 1 finding: ADR 0076's wait narrows the race but does not close it.
  - Coord-land proposed the lock (#24818), and Orc-Codeteam-jj recommended it (#24819).
  - The designer wrote the lines. Land builds it.
- **What changed in the spec:** SPEC-branch-flow-v5.5, three places.
  - **§8 step 1** gets "The zone's landing hold". For each squash, G6 takes that zone's landing-hold lock. Under it, G6
    writes the squash into the landing record as a member, reads its commit and approval, and merges it. Then it
    releases the lock.
  - **§9's opening paragraph** defines the lock. There is one per zone in the team's folder. It is neither the landing
    lock nor the ZIT lock, and it is always the last lock taken. G6 and the moves meet on one zone only, briefly.
  - **§9 step 3.** The landing holds a squash from when G6 writes it into the record. Just before it moves a zone, the
    move takes that zone's lock, reads the record again, and rebases only when no running landing holds the squash. It
    holds the lock for that read and that rebase only.
  - §8 step 1's ZIT-lock rule and the approvals lock are unchanged.
- **Why:**
  - **The race.** ADR 0076's wait read the landing record once, before the moves, and G6 wrote the record only when it
    saved the batch. A G6 that took a squash between that read and its zone's move still had the squash rewritten
    under its merge. That happened at 09:23 and again at 10:12 on 12-03.
  - **Only a lock closes it.** Closing a read-then-act race needs the write and the act on each side under one lock.
  - **Bob's 12-01 words hold.** He wrote "zone moves after a publish happen outside the landing lock" (creator #22757
    (c)). This lock is not the landing lock. G6 waits at most for one zone's rebase, never for the moves pass, which
    ran for hours on aimodel and moot (creator #24804 (1)).
  - **No deadlock.** The lock is held around nothing else, and nothing else is taken while it is held.
- **Not chosen:**
  - **The landing lock for the moves.** Bob's 12-01 order puts the moves outside it.
  - **The zone's ZIT lock for G6.** By Bob's 11-30 rule the ZIT lock never holds a landing (creator #22176 (1)), and
    it is held for whole ZIT runs.
  - **A G6 that skips a zone being moved.** The squash would miss its batch over a rebase that takes seconds.
  - **Checking after the merge that the squash was not rewritten.** It finds the break after it has happened, and
    jj's abandon hint can still empty the landing.
