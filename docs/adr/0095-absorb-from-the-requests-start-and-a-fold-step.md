# 0095: Absorb from the request's own start, and a fold step the seats may run

Date: 2026-12-08. Asked for by creator #26232 (required, inside the freeze); written by Designer-CodeteamJJ.

## What changed in the spec

- **§4 step 4, absorb's range.** It was `jj absorb --into '<zone>..@'`. Now it is `'<start>..@'`, where `<start>` is
  the request's record's `zone_boundary`: set at the cut, moved by each join, and the same start the join counts the
  request's own commits from. For a set member, the range leaves out its partners' commits, as the join does. The
  zone guard, which today holds absorb to exactly `<zone bookmark>..@` (`zone_guard_absorb.py`, S-21), holds it to the
  new range and names it when it refuses. Under ccwuji nothing changes, since `ccwuji absorb` takes no range and its
  own is the request's (Wuji ADR 0049).
- **§9 step 3, the fold of conflicts a later commit resolves (ADR 0077).** It is now a landing-script step,
  `codeteam-land <manifest> fold <zone|request>`, in place of a `jj squash` the seats may not run. It covers request
  folders as well as zones. It refuses a tip that is itself conflicted, a range with nothing conflicted, and, for a
  zone, a zone with a request folder open on it. The move's and squash's refusal tells the coordinator once per set of
  conflicted commits, and names no command a seat may not run.
- **§9 step 3, resolving a zone's conflicts.** The lead resolves on the zone's tip and joins, then the coordinator
  runs the fold. Resolving in each conflicted commit needed `jj squash` too.
- **§5 step 2.** After a conflicted join resolved on top, the lead runs the fold on its request, and G1's records
  stand.

## Why

- **Absorb.** A publish moves the zone onto the new origin, and an open request folder stays on the zone's old
  commits. `<zone>..@` then takes in those old commits, which are other requests' work. In tessera's tools zone,
  absorb rewrote them, and three folders went divergent and conflicted and were cut again by hand (tessera #21176).
  The guard enforced the bad range, so the role line alone could not be fixed.
- **Fold.** The spec told the lead or the coordinator to run `jj squash`, which their seats forbid. Tessera's sync
  zone sat on 30 conflicted commits under a clean tip, with the same instruction repeated every pass (tessera #21210).
  Mortar's cli lead had a join leave 13 of 14 commits conflicted, and no command it was allowed to run cleared them
  (mortar #10056). Both were cut again by hand.

## Readings that are mine

- `zone_boundary` is the start, not the record's `base`. After a join's rebase, `base..@` would take in the zone
  commits the request now sits on. `zone_boundary` is what the join moves and counts from (`zone_boundary.py`).
- The step goes with jj. Under ccwuji a conflicted join, move or squash makes no commit (Wuji SPEC-cli 01, exit 1).

The freeze limit (creator #25410 (4)) holds. The guard's range is narrower, and the fold changes no tree, so no test
is skipped. The only command it puts in a seat's hands is one that does what the spec already told the seat to do.

Later on 12-08: ADR 0096 makes absorb a landing-script step, `codeteam-land absorb <request>`, which reads the range
from the record, in place of a range the lead types and the guard checks. The fold's command became `fold <zone>
[--wo <request>]`, as land builds it.
