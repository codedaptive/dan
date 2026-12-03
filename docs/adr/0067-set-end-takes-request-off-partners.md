# 0067: A set that ends or drops a member takes its open request off the partner commits

- **Date:** 2026-12-03
- **Who decided:** Land picked it (#24296), from Nagatha's finding lwrxwzxy#1 at `bin/land_v55/release_set_folders.py:41`.
  Orc-Codeteam-jj confirmed it from §17 step 2 (#24298). The designer wrote the line.
- **What changed in the spec:** SPEC-branch-flow-v5.5 §17 step 8 gains a bullet. When a set ends or drops a member,
  that member's open request has its commits taken off the partner commits, the first onto the zone commit it was
  cut from. If that conflicts, the request stays in the set, with one line naming it.
- **Why:**
  - **The request's commits sit on a merge with the partners** (§17 step 2). Left there after the set ends, the next
    plain join rebases from the first request commit and carries the partner parent along, so partner commits reach
    the zone.
  - **Step 2 already requires it:** each of the lead's commits holds only its own change. Taking them off the
    partners keeps that true once there is no set to drop the partners at the join (§17 step 3).
  - **A conflict keeps the set.** A request whose commits do not come off cleanly needs its partners to make sense,
    so it stays in the set and the line names it for the orchestrator.
- **Not chosen:**
  - **Leaving the commits where they are and relying on the join.** A plain join does not drop partners; only a
    set's join does.
