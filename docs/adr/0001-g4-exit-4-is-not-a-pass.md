# 0001: G4 does not pass ccjin exit 4

- **Date:** 2026-11-28
- **Who decided:** Orc-Codeteam-jj (#20589, land's stage5-g4 #20563), on Orc-Jin's reading of SPEC-tensile
  (general.log, 2026-11-28 14:17). Written by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-tatertot-stage5, G4, gains two lines:
  - "A zone with no zone check": G4 records `no zone tests` only when the zone has no check id at level `zone`, and
    then does not call `ccjin`;
  - "Exit 4 is not a pass".
- **Why:**
  - The stage5-g4 build first passed exit 4 as `no zone tests`, but SPEC-tensile gives the two cases different exits.
    Exit 4 means a selected check ran to its end and ran no test (:307, verdict `no tests` :288). A level that
    selects no check is exit 2 (:302).
  - Exit 4 never proves (:245), so passing it would let a zone through G4 with a check that tested nothing.
  - Zone-tool calls no `ccjin` yet. Once zonetool's `ccjin` wrapper lands, it counts exit 4 as a failure, and both
    tools read it the same way.
- **Not chosen:** reading exit 4 as "no check selected". That is exit 2's meaning, and the spec's.
