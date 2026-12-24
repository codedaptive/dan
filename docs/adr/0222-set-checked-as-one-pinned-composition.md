# 0222: a set's sources are checked as one pinned composition, with a row per source

- **Date:** 2026-12-23
- **Status:** accepted. Land builds `tool-check --set` (Coord-land #47740). Until it ships, a set whose sources hold
  each other's work has no tool-check route to a join.
- **Who decided:** the designer, on Coord-land #47740, from creator #47737 relaying Designer-Wuji and Xiu (wave 4).
  It amends ADR 0219 amendment 2.

## What changed in the spec

SPEC v5.5 §17 step 4, "The route for a set's sources":
- step 3 is now one `tool-check --set <name>`, run on each source's pin `<zone>:<wo>@<commit>`. It makes one
  detached checkout of the merge of the pins and runs the check once there;
- each source's own diff comes from its own history, its pin against its `ccwuji status` base, never from the
  composition. Its findings are judged on its own paths, and an empty own diff stays could-not-run;
- one row per source is recorded, keyed by the composition id (the sorted pins and the composed tree), and by the
  rule digest and cctao version;
- a source joins only when its folder's HEAD equals its pin and its row is for the current composition id. A moved
  pin or a changed tree voids every row.

§5 step 1's record bullet names `tool-check --set` for a set's source. Its partner-ancestry bullet points to this
route, where it still said to refresh the source folder, which Wuji refuses for a request. The rejoin list's last
step runs the composition check on the new pins.

## Why

- **Wuji's join cannot give one folder the whole set.** Designer-Wuji confirms that `join --with` replays the
  request's own commits above the merge, and that a partner side holding this request's commits is replaced by
  that partner's zone tip. In wave 4 only CLI's folder could see all seven changes, and Xiu has the same shape
  (pins 830cf8d3, 4329d61e, c7f93856). The per-folder check of ADR 0219 amendment 2 would judge each other folder
  on a tree the set does not ship.
- **Each source is still judged on its own work.** The composition only gives the tree. The own diff and the paths
  judged come from each source's own history, so a pass is never borrowed and an empty own diff is never a pass
  (ADR 0219).
- **Invalidation stays exact.** The composition id covers every pin and the composed tree, so any move voids every
  row. Nothing is carried by ancestry, which git cannot tell apart after a fast-forward (the Jin #25690 review).
- **It is the first check of that tree, not a re-check** (rule 10). Each source is checked once, and the set's
  tree is built once instead of once per folder.

## Options not taken

- **Check in the one folder that holds every change (CLI's).** That judges one source's own diff. The others would
  borrow its pass, or have no record.
- **Copy the partners' commits into each folder.** That is the relabelling ADR 0219 refuses, and it changes the
  sources' identities.
- **Carry a source's pass by ancestry when its commits reach a partner's side.** Git cannot tell a request's
  incarnations apart, so that is a pass from missing evidence (§28 step 1).

## Amendment 1 (2026-12-23): an earlier member's join, shared paths, no approval outside a row (creator #47769 and #47770, Orc-Dan #47782)

Creator asked for three cases before land writes rows. Wuji has since confirmed, at wave 4, that CLI's join rebased
above the new merge 45eadeddb with all six pins and one own commit, 36bd49372. Each case follows from the composition
id, and none adds a new mechanism.

- **An earlier member joins.** A joined source's pin is the commit on its zone. A plain join leaves that commit as
  its pin, so the id and the other rows stand. A join replayed onto a moved zone gives a new commit, so the id is new
  and every unused row is void. Keeping rows across a replay would carry a pass by ancestry, the option this ADR
  refused. Only the sources still to join need a new row, so the cost is one more `tool-check --set`.
- **A path more than one source changes, `Cargo.lock` included.** Charging a shared file to one source would let
  the others join on lines no row judged. So every source whose own diff changes the path is judged on it, on its
  own lines. The composed file must come from a clean merge, so no line in it belongs to no source. A conflict is
  could-not-run, never a resolution land makes. The source that already holds the other's side commits the merged
  file as its own work, and the set is checked again.
- **Nothing is approved outside a row** (creator #47770: no bypass or unreviewed approval). A partner's pass, an
  own-folder record or an earlier composition never stands in for a source's row.
