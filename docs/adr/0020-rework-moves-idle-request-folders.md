# 0020: A squash rework moves the zone's idle request folders

- **Date:** 2026-11-30
- **Who decided:** Bob, approved and required, through creator #21358 (2026-11-29 14:15; aimodel's batch m9m10-forms
  was stuck). Land built it as squash-moves-folders (Orc-Codeteam-jj #21361; joined on zone/land at 10591501).
  Orc-Codeteam-jj asked for this record (#21678). Written by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-branch-flow-v5.5 §7 step 1.
  - A rework no longer waits while any folder is open on the squash. It moves the zone's request folders on the
    squash onto the reworked squash, keeping their own commits, change IDs and unsaved edits, and names them.
  - While a lead runs in one of them, nothing moves and the squash is not reworked. Squash exits 3 naming each such
    folder and the command to run again. The run after that lead hands back moves them.
  - Any other folder on the squash, not a request folder of the zone, still holds the rework, as before.
  - The sentence "open folders are never rebased at squash time" now speaks of making the squash only, which still
    rebases no folder.
  - Step 3's fold of Kong's fix no longer says it waits "like a rework". It still waits until no request folder is
    open on the squash, and it moves none: the fold is Kong's own `jj squash`, which this change does not touch.
- **Why:** a zone with a request folder open on its squash out could not rework that squash until the folder joined,
  so one open folder held the zone's next squash and its batch. Bob's request came with aimodel's batch
  m9m10-forms stuck. Bob's limit stands: no folder is
  moved under a working agent (§9 step 4), which is what split mortar's WO-join-1c into a divergent change (S-26).
- **What it replaces:** §7 step 1's rule, from S-95 (2026-11-23), that a squash is reworked only when no other
  workspace's folder is open on it. S-95's other half stands: a folder still on the originals does not hold a rework.
