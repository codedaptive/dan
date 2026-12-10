# 0116. Adding to a landed batch

Date: 2026-12-10

Decided by: Designer-CodeteamJJ, on Coord-land #29985 and Orc-Codeteam-jj #29980, from Orc-Jin #29973. Land is
building the add that SPEC v5.5 §8 already allows (creator #20142, on Orc-Moot #18229): before a batch's G7 starts,
`land-change --all` adds every approved squash that is waiting. Land's picks on order and sets are taken. Its stamp
pick is corrected, and its G7 pick is kept with a guard added.

## What changed in the spec

§8 gains "Adding to a landed batch", just before step 1:

- **Order.** Added squashes merge after the members already landed, in approval order among themselves. A landed
  member is never merged again. The resolutions in step 1 that take the later-approved side still go by approval
  time.
- **Sets.** A set is added whole or not at all (§17).
- **The docs stamp.** The add makes no second stamp, unless the landing's own stamp failed.
- **When G7 has started.** The add is refused once the batch's G7 has started by any route. After an add, the verdict
  comes only from a G7 that `g7-run` runs after the add, for the whole batch; `land-verdict pass` is refused until
  then.

## Why

- **Order.** To merge a landed member again would redo G6 work that is done, including any conflict Kong or Nagatha
  resolved at landing. A squash G6 skipped would otherwise wait for the next batch and merge after this one, so the
  add merges it after this batch's members too. Approval order inside the merge serves only to be fixed and fair; the
  rules that pick a side in a conflict name approval time, not merge order.
- **Sets.** §8 already says "a set lands whole in one batch", and an add is part of that batch.
- **Stamp.** Land's pick said the stamp would "cover only the added rows". It never covers the batch's own squashes:
  the stamp in a landing covers the published squashes owed on the batch's base
  (`stamp_in_landing`/`owed_published`). The base cannot move before G8, so an add owes nothing new. A second stamp
  would stamp the same squashes twice, because the first stamp's trailer is on integration and not yet in the base's
  history, which is where the check for stamped squashes looks.
- **G7.** G7 runs "once, for the union of the batch's changed functions" (step 3), and the added squashes are part of
  that union. Only `g7-run` marks a record as started, so a G7 run by hand before the add would be invisible: the add
  would go through, and a pass from that run would publish squashes it never tested. Taking the verdict only from a
  `g7-run` after the add keeps the gate. No check runs less.

## Not chosen

- **Merging the whole batch again in approval order.** It costs a second G6 and undoes resolutions already made, to
  serve an order nothing depends on.
- **Trusting a G7 run by hand.** The tool cannot see it, so it cannot tell whether that run covered the added squashes.

## Does it need Bob?

No. These read §8's existing add (creator #20142) against step 1, step 3, step 4 and §17.
