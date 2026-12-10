# 0115. G1 reads three walls cases as the zone guard does

Date: 2026-12-10

Decided by: Designer-CodeteamJJ, on Coord-land #29972 and Orc-Codeteam-jj #29966. The question came from Kong's four
boundary findings on hooks' squash lrzrsotsww (7c5d562c, the after-call check of what a lane's Bash call writes): in
these cases G1 let through a write that the guard refuses. Land's three picks are taken, and the third is made exact.

## What changed in the spec

SPEC v5.5 §18 step 3 ("G1 checks it") gains "Three readings of the walls":

- **`orchestrator_owns` comes first.** A path the manifest's `orchestrator_owns` lists is outside every other zone's
  walls, even inside that zone's folder, its `owns` or its reference docs. This matches its precedence over
  `lane_shared` (§20 step 1).
- **Where reference docs live.** A zone's reference docs are its `<ZONE>_*.md` files in `docs/reference`,
  `docs/_public/reference` or `docs/internal/reference`. Elsewhere, a `<ZONE>_SPEC.md` or `<ZONE>_INTERFACE.md` counts
  only when it lies in the zone's folder or `owns`. Which file the docs stamp treats as a zone's SPEC is unchanged.
- **`orc`'s G1 has walls.** A file inside a code package folder fails orc's G1, and the failure names the lane whose
  area covers it. The guard already refuses the orchestrator that write.

## Why

SPEC v5.1 §5 asks that "landing and the guard give a doc to the same zone". §12's G1 row and §18 step 3 check "the
walls", but v5.5 never said which walls. In each of the three cases the guard was stricter than G1:

- `share/lane_walls_refused_by.py` asks `orchestrator_owns` first; `core/queue/outside_walls.py` did not ask it at all.
- `share/lane_walls.py` keeps reference docs to three folders, while `core/docs_pass/zone_docs.py` accepted a zone's
  `<ZONE>_SPEC.md` anywhere.
- `outside_walls.py` returned nothing for orc, although §2's ZWT row (Bob, 2026-11-14) gives orc walls and the guard
  enforces them (`orc_package_refusal.py`).

Until now the gap only mattered when a write got past the guard. Hooks' after-call check now catches and undoes such
writes, so G1 must not pass what the guard refuses. Each reading makes G1 stricter, and only where the guard was
already stricter. No check runs less, and no file passes that failed before.

Orc's walls follow the guard's reading of §2 (never a file inside a code package folder), not a list of allowed kinds
of file. "Root files, docs, manifests and scripts" names what orc holds; it does not define a check. The guard lets
the orchestrator write a path a lane owns outside any code package, and orc's squashes carry such files (manifests,
creator's hotfixes).

## Not chosen

- **One rule, "G1's walls are the guard's walls", for every case.** For a lane whose path is `.`, SPEC v5.1 §5 counts
  only the lane's `owns` as its zone at landing, while the guard lets it edit anything no other lane holds. The
  question asked about three cases, so the general rule is left for Bob.
- **Orc's walls as only root files, docs, manifests and scripts.** No line defines "scripts", and the result would be
  stricter than the guard for orc's own carries.

## Does it need Bob?

No. These are readings of SPEC v5.1 §5 and §2's ZWT row. The question of one rule for lanes whose path is `.` is
left open.
