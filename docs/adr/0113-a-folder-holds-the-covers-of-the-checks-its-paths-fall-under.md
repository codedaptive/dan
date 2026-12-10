# 0113. A folder holds the covers of the checks its paths fall under

Date: 2026-12-09

Decided by: creator #29202 (from shared #29108) for request folders. Orc-Codeteam-jj #29207 ordered it as land's
folder-covers-jin. Designer-CodeteamJJ wrote it into the spec on Coord-land #29346, which asked about the zone folder
and init after Kong held that part of the order back (severity 1).

## What changed in the spec

- SPEC v5.5 §3, the RWT row. On a ccjin team, a request folder also holds the tracked covers of each check one of its
  paths falls under, read from `ccjin checks --json`. `wo-cut` adds them at the cut and `folder-widen` at each widen.
- §11 step 4. On a ccjin team, the files that G4's run widens the zone folder by include those covers. `ccwuji init`
  is not given them.

## Why

- **The request folder.** A check could not run in a folder that left out part of its covers: G4 refused such a run
  with "left out paths" (Orc #29207). A request cut to `tests/unit/x.py` could not prove `tests-unit` until its lead
  added `scripts/interface` by hand at the cut, the workaround creator #29202 names. §3 already counts the zone's
  owned tests as needed by every request folder, and the covers of a check that the request's paths fall under are
  needed in the same way.
- **The zone folder gets them for G4's run.** §11 step 4 already widens the zone folder, for G4's run, by the files
  outside the zone's paths that its tests load. The covers are such files, so land's widen of the zone folder for G4
  adds them, and no new mechanism is needed.
- **Init is not given them.** Land's pick was to give them to init as well. ADR 0099 says why init gets only the
  zone's own paths and its deps': Wuji records a zone's paths once, at setup, as its folder's lasting cone.
  - A check's covers change whenever a `jin.toml` does. Covers recorded at setup would go stale, while a widen reads
    them fresh from `ccjin checks --json` for each run.
  - On codeteam-jj, `tests-unit` alone covers bin, share, zone/zone*, roles, teams, scripts/interface and
    tests/unit. Every zone folder, and its index (§3, "The zone's checkout only"), would hold most of the repository
    for good.

## Does it need Bob?

No. product.md asks for Bob's go-ahead only on a change to a stage, a gate, a lane cut or a check rule, and a
folder's sparse cone is none of these. Wuji's zone paths set only a zone folder's cone (Wuji SPEC-folders,
make_zone_folder). A lane's walls come from the owns list in its manifest, which this leaves unchanged.

The freeze limit (creator #25410 (4)) holds. Checks that could not run in a narrow folder now can, and none runs on
fewer files.
