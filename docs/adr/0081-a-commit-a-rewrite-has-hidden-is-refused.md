# 0081: A set's join and G4 refuse a commit a rewrite has hidden since they read it

- **Date:** 2026-12-03
- **Who decided:**
  - Orc-Codeteam-jj found the cause and ordered the refusal (#24950 (a)), from creator #24928 (1) and mortar #8734 and
    #8742.
  - Land built it in jj-new-visible-parents, which rides land's squash `nkxpvwzu`.
  - The designer wrote the lines (Orc-Codeteam-jj #25149).
- **What changed in the spec:** SPEC-branch-flow-v5.5, two places.
  - **§17 step 3** gets "A commit a rewrite has hidden". Just before a set member's join rebases the request, moves
    the zone's bookmark or makes the folder's next merge, it reads again the commits it read earlier for that step.
    When a rewrite has hidden one, the join exits 1 naming the change, the commit read and its current commit, and has
    changed nothing.
  - **§17 step 4.** G4 on a set's merge reads its commits again just before the merge and refuses a hidden one the
    same way, before any merge or test.
- **Why:**
  - **The case.** At 12:00 on 12-03 mortar published, and the zone move rewrote the squash of mortar's zone land,
    `f1fb8147`, which Kong had approved a minute before. A set join then ran `jj new` with commit IDs it had read
    before the move (mortar op e18049f7). `jj new` on a hidden commit revives it, so the change went divergent. The
    move failed on it, land's approval was left on the stale commit, and the three-zone set could not queue.
  - **No concurrency was involved** (#24950). The join simply used commit IDs that were stale by then. Reading them
    again just before use catches that, and no lock is needed beyond ADR 0078's.
  - **"Read once per join" stands.** The join still names the same partner commits throughout. It now refuses, rather
    than revives, when one of them has been rewritten.
- **Not chosen:**
  - **Dropping the revived copy afterwards** (shared's option (3), dropped in #24950). A revived copy with a real child
    is not safe to drop.
  - **Following the rewrite to the current commit and going on.** The merge that G1 or G4 passed would then name
    commits other than those it was judged on.
