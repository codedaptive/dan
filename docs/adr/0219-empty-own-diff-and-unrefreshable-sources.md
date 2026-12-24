# 0219: an empty own diff is not a pass; the route back for a source that cannot be refreshed

- **Date:** 2026-12-23
- **Status:** accepted. Land builds the empty-diff refusal. The route uses existing verbs.
- **Who decided:** the designer, on the two gaps Coord-land named in its wave 4 route check (#47602, for creator
  #47545 and Orc-Dan #47552).

## What changed in the spec

- **zone/docs/SPEC.md, tool-check, "An empty own diff is not a pass".** A request that has own commits but an empty
  own diff, from the base `ccwuji status` reports to HEAD, could not run (exit 2). The line names the commits and
  the base, and nothing is recorded.
- **SPEC v5.5 §17 step 4, "A source that cannot be refreshed".** A dropped or gone source comes back only as a new
  request, in this order:
  1. name the set again;
  2. move the partners off the old commits;
  3. cut the new request `--with` its partners, with its work committed as its own and checked fresh.

## Why

- **A silent pass.** Land found that when a refresh leaves a request's own commits under the merge, its own diff is
  empty. Tool-check then recorded a pass, `no file to check`, without running `cctao` (`command.py:174-176`). The
  request has work, and none of it was judged. A pass from missing evidence is what §28 step 1 forbids. The case is
  plain from the record (own commits exist, own diff is empty), so it refuses. Whether Wuji's refresh can leave the
  commits there is the question land put to Wuji through creator. This line makes Dan safe whatever the answer.
- **Dropped and gone sources.** The supported route refreshes each source folder onto the composed merge. A
  dropped source's tip sits under `refs/wuji/dropped/`, and a gone folder has nothing to refresh. So the work can
  return only as a new request, and a new request is a new identity. Without an order, that is the Jin #25690 trap:
  partners still carrying the old commits make the new request's own delta empty, or leave it partial. The three
  steps avoid it with verbs that exist today: `set`, `ccwuji folder refresh`, and `wo-cut --with`.
- **No relabel and no carried evidence.** Creator's bar (#47545) holds. The work is committed again as the new
  request's own. A trailer may say where it came from, but no record of the dropped tip counts for it.

## Options not taken

- **A Wuji verb to revive a dropped request under its old identity.** That would be Wuji's design. The three steps
  need nothing new, so the question can wait for Designer-Wuji, if ever.
- **Let the empty-diff pass stand.** It is a pass with no evidence.

## Rows owed (land)

- own commits under the merge with an empty own diff: could not run, nothing recorded;
- a request with no own commits: unchanged;
- a dropped source re-cut as a new request after the partners moved off it: its own diff holds the work, and
  tool-check runs `cctao` on it.

## Amendment 1 (2026-12-23): a pointer in §5 step 1, and partner ancestry as a cause (creator #47629, Coord-land #47645)

- **§5 step 1 gains "An empty check of a non-empty change is not a check".** It points at the tool-check line, so
  the join's reader meets creator's rule where the join is described: an empty check of an expected non-empty
  change is invalid.
- **Cyclic partner ancestry.** At Xiu, cli's 208fd123 held ting's original 830cf8d3, so ting's recut had an empty
  own delta. Land proposed refusing whenever a partner's side holds this request's own commits. That would also
  refuse a mutual set, where §17 step 3 already leaves those commits out of the side and the own diff is not empty:
  the first valid case in the Jin #25690 review. So the test stays the empty own diff, and partner ancestry is what
  the refusal names as its cause, with the step to take: refresh the source folder and read `ccwuji status`'s base
  first.

## Amendment 2 (2026-12-23): the route goes through the join, not folder refresh (creator #47697, Coord-land #47711)

The first text sent each source request to its composed merge with `ccwuji folder refresh --with`. That was wrong.
Wuji's SPEC-cli refuses `folder refresh` for requests, since only zone folders refresh, and Wuji and Xiu both
confirmed it. Land found the supported route on zone/land 7b0fb855c. `codeteam-land join <wo>`, with partner sides
missing, calls `ccwuji join --with` each partner. That puts the source folder on the composed merge and answers
moved, exit 3, with nothing joined. Then tool-check checks the exact composed tree, and the join runs again. The
§17 step 4 text now says so, and the dropped-source steps use the same join to move partners off old commits. Wuji's
designer is asked, through creator, to confirm that after `join --with` the request's own commits sit above the
merge, with the merge as the status base. If they do not, the empty-own-diff rule makes the check could-not-run,
never a pass.
