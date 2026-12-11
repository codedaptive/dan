# 0050: A zone gate names a folder zone's own checks by id, never by path

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj #23713, from creator #23707 (required, throughput) and
  Orc-Moot #23698. It takes Orc's pick and adds one point Orc's wording left open: checks under a nested zone, the
  root's included, are not the outer zone's. Land builds G4's side as `g4-own-checks`.
- **What changed in the spec:** SPEC-tatertot-stage5:
  - §1 gains "A folder zone's own checks". A folder zone's checks at a level are those declared in the check files at
    or under its path. Checks under a nested zone's path are not its own, so the root's are the top `jin.toml`'s and
    those of check files under no lane's path. They are never chosen by cover.
  - A zone gate reads these checks from the check files and names them by id. It never passes the zone's path to
    ccjin. The folder-zones row of the forms table says so.
  - §1's group rule, and §2's G1 and G4 "What runs", say the same.
  - G4's "no zone tests" for a folder zone now comes from the zone's own check files, not from a status answer for
    its path.
- **Why:**
  - The spec's folder-zone form rested on ccjin 0.3.0's rule: a path selects the checks declared at or under it. So
    `--level <level> <zone path>` named the zone's own checks.
  - ccjin 0.4.0 selects a path by cover. On moot, `ccjin status packages/kits/CorpusKit --level zone` selected 24
    zone checks across 14 zones, every downstream kit whose checks cover CorpusKit's files, and not CorpusKit's own
    3. That breaks rule 11 (a ZIT stays inside its zone), runs for hours against the 30-minute cap, and leaves the
    zone's own checks unrun.
  - Naming checks by id gives the same set under either ccjin build, as the owns form already does.
  - The nested-zone point keeps the root's G4 from taking every zone's checks, since every lane's path lies under
    `.`.
- **Not chosen:**
  - Selecting by cover and keeping only the checks declared under the zone's path. On moot, ccjin's answer for the
    path left the zone's own checks out, so there was nothing to keep.
  - A per-lane `jin_checks` list for every folder zone, creator's go-around for moot. It works, but it makes every
    team list by hand what its check files already say. A lane that lists `jin_checks` is still named by those ids,
    as before.
  - Fixing G4 alone. The forms table defines the zone's checks for G1, G3 and G4 alike, and a path selects by cover
    at every level.
