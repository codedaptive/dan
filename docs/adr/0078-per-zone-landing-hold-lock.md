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

## Note, 2026-12-08: the hold on a ccwuji team (shared #26820)

- **What changed in the spec.**
  - §9 step 3 gets "On a team whose history is `ccwuji`". One `ccwuji after-publish` call moves every zone and brings
    its folder. Zone by zone, before the call, the move takes the zone's ZIT lock without waiting, then its
    landing-hold lock, and reads the landing record again. It holds every lock it took across the call and the
    re-squashes after it.
  - §9's lock rule names this as its one exception, and §8 step 1 says G6 waits at most for that call and those
    re-squashes.
- **Who decided.** Shared asked. The designer chose this while Bob is away, for his review. The code is already on main:
  `move_zones_onto.py:14-18`, `hold_checked.py` and `codeteam_jj_ccwuji_move_zones.py`, where every lock taken is held
  across the one call and the re-squashes. The spec catches up to it.
- **Why.**
  - **The hold must cover the re-squash.** Wuji's `after-publish` does not rewrite a squash that is out: it leaves it on
    the old origin. codeteam then re-squashes the moved zone with the same change ID. If G6 took the old squash
    meanwhile, the landing would publish it while the zone's new squash, with its approval kept on the same patch, waits
    to land a second time.
  - **One call for every zone.** That is Wuji's verb. So a zone's hold cannot end before the call does.
- **What it costs, against this ADR's bound.**
  - G6 used to wait at most for one zone's rebase. On a ccwuji team it waits at most for one `after-publish` call and
    the re-squashes after it.
  - The waits that made jj's moves pass run for hours stay outside. A zone whose ZIT lock is held is skipped, not
    waited for. `after-publish` never waits on a request folder.
  - Bob's #22757 (c) still holds: the moves take no landing lock.
- **No deadlock.** While it holds one zone's lock, the move takes only the next zones' ZIT locks, without waiting, and
  their landing-hold locks. G6 holds one landing-hold lock at a time and takes nothing under it.
- **Not chosen.** One `after-publish` call per zone, each under its own zone's hold, as written on 12-03 for history
  `mr` (next-review fact 10fa30a0, still parked). It would run the published zone's after-publish once per zone and
  would ask Wuji to accept that: a new Wuji gap before the move, only to shorten G6's wait.

## Note, 2026-12-09: a batch's published zones (Coord-land #28524)

- **What changed in the spec.** §9 step 3's ccwuji bullet gets "A batch": `after-publish` names one published zone,
  so a batch that published several zones makes one call for each, naming it as the published zone, and the zones
  not published go in one of those calls. No published zone is ever among a call's `--move` zones. §8 step 1 and the
  bullet's last lines now say G6 waits for the call that moves its zone.
- **Who decided.** Land asked while building batch-publish-moves (Orc-Codeteam-jj #28370; `move_zones_onto.py:55`).
  The designer wrote it while Bob is away. It is Wuji's own contract (Wuji SPEC-land 05, "After a batch, the caller
  makes one call per published member zone"), so the spec catches up to Wuji and to the code; nothing new is decided.
- **The hold is unchanged.** Each call's zones keep their locks across that call and its re-squashes, as above.
