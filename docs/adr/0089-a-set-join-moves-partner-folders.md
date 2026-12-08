# 0089: A join moves the folders on its request's commits, safely, under the set's ZIT locks

- **Date:** 2026-12-07
- **Who decided:**
  - Land built the fix for mortar's divergent change (Orc-Codeteam-jj #25700; Coord-land #25855, change-reviewer
    PASS). It is a bug stopping mortar, inside the freeze (creator #25410 (1)).
  - Orc-Codeteam-jj ruled (#25856) that SPEC v5.5 §9 step 4 is about the moves after a publish. A set join's
    rewrite of a partner folder follows from §17 step 3, and §9 step 5 already has the landing script update a folder
    it moved.
  - Kong asked for the text to say so. The designer wrote it.
- **What changed in the spec:**
  - SPEC v5.5 §9 step 4: one sentence says the step is about the moves after a publish, and points to §17 step 3 for
    a join's rebase.
  - SPEC v5.5 §17 step 3, three new bullets:
    - "Other folders on the request's commits": the join reads each such folder before the rebase and updates it
      after, and the edit-in-between window stays open.
    - "Locks": every zone the join rewrites under, ZIT-locked for the whole join, in zone-name order.
    - "A set changed mid-join": exit 3 before anything is rewritten.
- **Why:**
  - **jj already moved those folders.** `jj rebase -s` moves every descendant of the request's first commit, so a
    partner folder on a merge with the request's commits moved under its agent before this fix. Nothing read it first,
    so an unsaved edit there was snapshotted later at the old operation, and the change went divergent (mortar,
    #25700). The fix reads each folder first and updates it after. That makes a move the spec already allowed safe,
    and adds no new kind of move.
  - **§9 step 4's scope.** It sits in Stage 6, After a publish. It says how an RWT reaches the new origin (at its
    join), and its one exception is the hotfix's post-publish move. A join's own rewrite is Stage 2's (§5, §17 step
    3).
  - **The locks.** A set join rewrites under its partners' zones as well as its own. §6 step 2 already keeps a join
    out while a zone's ZITs run. Taking every such zone's lock extends that to the partners, and zone-name order keeps
    two joins from each holding one lock while waiting on the other's.
  - **No weaker check.** Nothing runs less. A join now waits where it used to race.
- **Not chosen:**
  - **Refusing a join while a foreign folder sits on its commits** (the order's fallback). It would stall every set
    join while a partner request is open. Land's evidence is that the move already happened, unsafely.
  - **A folder lock that sessions also take**, to close the window between the read and the update. That reaches into
    every session's jj calls. The window is named as a known limit instead.
- **Known limit:** an edit made in a moved folder between the join's read and its update can still fork that
  folder's working copy.
