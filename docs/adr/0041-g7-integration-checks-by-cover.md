# 0041: On a ccjin team, G7 picks integration checks by the changed files they cover

- **Date:** 2026-12-01
- **Who decided:** Orc-Codeteam-jj #23249 and #23250, for creator #23226, marked required (correctness), on land's
  preflight #23245. Written into the spec by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-tatertot-stage5:
  - §1 "How a gate selects a zone's checks" limits the path rule to the zone gates (G1, G3, G4).
  - §1 "Which integration checks run" now says G7 runs every integration check whose covers take in a file the batch
    changed, whatever the lanes' form:
    - on ccjin 0.4.0 or later, `ccjin run --level integration <files>`, where exit 2 means nothing covers them;
    - on 0.3.0, `ccjin run --level integration .` on every batch.
    The landing script reads the installed version.
  - The G7 entry in §2 and step 1 of §3's carry-over follow it.
  - Decision 4 records the change and what was not chosen.
- **Why:** on moot and aimodel, G7 scheduled the compile only, so batches published with their integration tests
  unrun.
  - Their cross-zone checks are declared in the top `jin.toml`. G7 named folder zones by path, and ccjin 0.3.0
    selects a check by where it is declared, not what it covers, so it never selected those checks.
  - A glob lane has no manifest entry to carry ids, and a lane named by ids with no integration ids ran nothing.
  - ccjin 0.4.0 selects by cover, but it is not released yet (source only, `~/devlop/jin` ddecfac9, Coord-land #23245).
- **The designer's notes:**
  - On 0.3.0 the fallback runs every integration check, against the letter of Bob's D615 ("never every kit"). It
    lasts until 0.4.0 is installed, and the spec says why: an integration test left unrun is worse than an extra
    one. On 0.4.0 the checks' covers keep D615's narrowing.
  - v5.5 §8 step 2's reach stays, for routing G7's failures (v5.5 §8 step 3).
- **Not chosen:** keeping the zone-by-zone pick from v5.5's reach. A check declared in the top `jin.toml` belongs to
  no zone's path, so that pick can never select it.
