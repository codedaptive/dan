# 0185: A member zone whose joined work carries no named order runs the plain G4

- **Status:** accepted. Land's set_g4_stale (approval/set_g4_stale.py) and zit tie a squash to a set by its zone
  alone. They now read the zone's joined `Wuji-Request:` lines instead (order set-g4-stale-followups or the next land
  order).
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering creator #43833 and Coord-land's answer to creator #43803). Nothing new is
  decided: it states for G4 what §17 step 5 (ADR 0159) already says for the squash.

## What changed in the spec

1. **SPEC v5.5 §6 step 2, "For a member of a set".** A zone is a member there only while its joined work since the
   base carries a work order the set names. That is read as §17 steps 5 and 8 read a squash's `Request:` and
   `Wuji-Request:` lines. A member zone whose joined work carries none runs the plain G4 on its own newest commit, and
   its squash lands alone. A pass recorded on a partner merge does not stand for that squash.
2. **SPEC v5.5 §17 step 4.** It opens with the same scope.

## Why

- **The case.** Land is in set ccdan-names. Its member order, ccdan-names-land-2, is saved and unjoined, and none of
  zone/land's unpublished commits carries a `Wuji-Request:` line naming a ccdan-names order (`git log
  develop-1.x..zone/land`, read 2026-12-23).
- **Why the squash could not land.** set_g4_stale still tied land's squash to the set by zone. Six active partner
  zones moved within the 76 minutes a set G4 takes, so the squash could never land. Coord-land had asked for a join
  freeze across the set to get it through.
- **§17 step 5 already settles the squash.** A member zone's squash that carries none of the named work orders "lands
  alone, as any squash, and the set never holds it back".
- **G4 must test the tree that lands.** §17 step 2: "A partner merge at G1 with a partner-less zone at G4 would test
  two different trees." A squash that lands alone is proven by a G4 on its own zone, so the 04:47 pass on a merge with
  six partner tips does not stand for it.
