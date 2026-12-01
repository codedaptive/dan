# 0027: A landing never waits on a zone's ZIT lock; shared list files are merged at landing

- **Date:** 2026-11-30
- **Who decided:** Bob approved both as required (creator #22176), from aimodel #21669. Designer-CodeteamJJ wrote the
  spec text, on Orc-Codeteam-jj's request (#22178), and made the calls listed below.
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 §8 step 1 gains a bullet: the zone's ZIT lock never holds a landing.
    - G6 reads the squash's commit, and Kong's approval at that commit, once, and lands exactly that commit.
    - ZITs and joins go on beside it.
    - The landing waits only for a squash command that is already running. A rework or withdraw of a squash that is
      in a landing waits for that landing, or exits 3 naming it.
    - G8's second read of the reviews is unchanged. G4 runs again on the new zone tip after the publish, as Stage 6
      step 3 and Stage 3 step 5 already say.
  - The same step's skip bullet no longer names "refused at a lock", since the ZIT lock was the lock it meant.
  - §8 step 1's no-send-back rule for `Cargo.toml` and `Cargo.lock` now covers shared list files too:
    - both sides' entries are kept, and an entry both sides added alike is kept once;
    - where both changed the same entry, one removed on one side and changed on the other stays, with the change;
    - any other same-entry clash takes the later-approved squash's version, and the zone whose version was dropped
      is told.
  - §7 step 3 and the G6 row in §12 name shared list files beside the Cargo files.
  - §20 is retitled "Files the lanes share" and gains step 4. The manifest's `[land] shared_lists` names the files.
    It defines an entry, and it grants no edit right.
- **Why:**
  - Aimodel's training squash tlzlpukl, approved, was skipped twice at G6 because zone/training held its ZIT lock for
    later work, and the omega machine sat idle for over 2 hours. The landing took that lock only to read the squash
    consistently. ZITs and joins do not touch the squash; only the zone's squash command does. So keeping the landing
    and the squash command apart is enough.
  - GLiClassEdge's squash stkuzpnn went back for a `tests/lanes.json` conflict: two lanes had each added their own
    entries. Keeping both sides' entries loses nothing.
- **Calls the designer made where Bob's text was silent:**
  - Shared list files are named in a manifest list, `[land] shared_lists`, rather than found by a rule. A conflict
    does not show whether a file is an add-only list. It is a separate list from `lane_shared`: a file the walls
    already let the lanes edit needs no new edit right. Aimodel's `tests/lanes.json` is one; GLiClassEdge's squash
    changed it.
  - Bob's rule is "the same rule as Cargo.toml", so a same-entry clash never goes back either. A removal against a
    change keeps the change, as in `Cargo.toml`. Any other clash takes the later-approved squash's version, since a
    list file has no compile check to choose by, and the other zone is told so it can fix forward.
  - A rework or withdraw gives way to a landing in progress, never the reverse. Landing a commit that a rework had
    replaced would make the replaced version visible again beside the new one, under one change ID.
- **What it replaces:** the landing's exit 3 under a held ZIT lock (`land_under_zit_lock`), and the send-back for a
  shared list file conflict.
