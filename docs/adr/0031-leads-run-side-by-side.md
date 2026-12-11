# 0031: A zone's leads run side by side, even on the same files

- **Date:** 2026-12-01
- **Who decided:** Bob, 2026-11-30, through creator #22139 (A) and #22162. Written into the spec by
  Designer-CodeteamJJ on Orc-Codeteam-jj's request (#22270), from Kong's sev 3 check finding on runtime's
  role-seat-parallel-leads (runtime #22269).
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 §4 step 1: a zone may hold several requests at once, and their leads run side by side, even
    on the same files. Overlap never makes a request wait. The later one to join rebases onto the zone, and a conflict
    goes back to that request's lead.
  - §5 step 2: a conflicted join goes back to the request's lead, which resolves it and runs G1 again.
- **Why:** Bob's rule went live in the catalog (df03b3de) and in the role templates (`roles/zone-v55.md:22`,
  `roles/orchestrator.md:14`), but the spec said nothing, so the role text had no spec line under it. The join
  already works this way: `bin/land_v55/cmd_join.py:63-67` rebases the later request and sends a conflicted one back
  to resolve, test and join again.
- **What it replaces:** the role texts' old lines, "Leads run side by side only on disjoint file sets." and "A lane
  holds one request at a time unless two touch disjoint files." The spec never carried that limit.

Correction, 2026-12-09 (creator #29124, Bob's go; Orc-Codeteam-jj #29131): the role templates did not change on 12-01.
On main, `roles/orchestrator.md:14` (last changed 11-01) and `roles/zone-v55.md:22` (last changed 12-07) still held the
old lines quoted under "What it replaces". The templates changed on 12-09, in creator's live hotfix b4783347
(tptyunmo), which runtime carries to main. The catalog change (df03b3de) and the spec lines above stand as written.
