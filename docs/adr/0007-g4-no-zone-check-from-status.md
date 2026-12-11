# 0007: G4 learns "no zone check" from ccjin status

- **Date:** 2026-11-28
- **Who decided:** Orc-Codeteam-jj (#20725), confirming Coord-land's reading for stage5-g4 (#20718). Written by
  Designer-CodeteamJJ at Orc's request (#20729).
- **What changed in the spec:** SPEC-tatertot-stage5, G4, "A zone with no zone check":
  - "does not call `ccjin`" now reads "does not call `ccjin run`";
  - a folder zone's answer comes from `ccjin status --level zone <zone path> --json`, where an empty checks list with
    no problems means no zone check;
  - an owns zone's answer comes from the lane's `zone` ids;
  - a status answer with no checks list means `ccjin` could not start, so G4 fails.
- **Why:**
  - The old line said G4 calls no `ccjin` at all, but for a folder zone only `ccjin` knows which checks the zone's
    `jin.toml` declares at level `zone`.
  - Reading a malformed answer as "no checks" would pass a zone whose checks never ran.
