# 0026: A rework leaves every request folder where it is; lane_shared, and Cargo conflicts at landing

- **Date:** 2026-11-30
- **Who decided:** Bob approved both as required (creator #22110), from Tessera's 52-hour landing delay on the kernel
  move. Designer-CodeteamJJ wrote the spec text, on Orc-Codeteam-jj's request (#22111).
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 §7 step 1: a rework takes only the zone's joined commits and leaves every open request
    folder of the zone where it is, with or without a running lead. No request folder holds it. Each folder is
    rebased at its next join, as Stage 2 step 2 already rebases any folder. The text this replaces said the rework
    moved the zone's idle folders onto the reworked squash and exited 3 while a lead ran in one (ADR 0020). It also
    said a folder on the originals did not hold a rework, which the new text covers. A folder that is not a request
    folder of this zone still holds the rework, as before.
  - §7 step 3: the fold "moves no folder"; the words "only a rework does" went, since a rework no longer moves one
    either. The fold still waits until no request folder is open on the squash.
  - §8 step 1 and the G6 row in §12: a squash conflicted only in `Cargo.toml` and `Cargo.lock` files goes back to no
    zone. Kong resolves it at landing: `Cargo.toml` by keeping both sides' additions, `Cargo.lock` by letting cargo
    regenerate it, never by hand.
  - New §20: the manifest's top-level `lane_shared` lists paths any lane may edit. It is empty by default, and
    `orchestrator_owns` still wins. Creator sets it to `["Cargo.toml"]` on Rust teams.
  - `docs/new-team.md` §3 names `lane_shared` beside the orchestrator's ownership of the workspace root.
- **Why:**
  - Tessera #18332: a re-squash refused (exit 3, "folders open on its squash out") while a found-work folder was open.
    The only way around it, `folder-remove --force`, discards work, so a milestone squash waited on found work. A
    join already rebases a folder the zone has moved past, so leaving the folders costs nothing at the join.
  - A lane that needed a new dependency had to hand the root `Cargo.toml` line to the orc zone, because no lane owns
    it. Once lanes may edit it, two zones' squashes can both change it, and a conflict there is mechanical:
    sending a squash back for it would cost a round of handoffs for no change to the code.
- **Calls the designer made where creator's text was silent:**
  - "Every open request folder" is read as written: the rework moves no request folder, idle or not, not only the
    ones under a running lead.
  - The fold's wait (§7 step 3) is not part of the approval and stays.
  - A `Cargo.toml` conflict that keeping both sides' additions cannot resolve, because both sides changed the same
    entry, goes back as any other conflict: the stated resolution does not apply to it. (Bob reversed this later the
    same day; see below.)
- **Later the same day** (Bob, creator #22158, correcting the call above):
  - No exception. A conflict in `Cargo.toml` or `Cargo.lock` never sends a squash back, the same entry included.
    Kong resolves it at landing. If he cannot finish it, he approves the squash and passes it to Nagatha with the
    resolution, and she makes it at landing. A send-back is never the result for these files.
  - §8 step 1 now says so. For a dependency's version that both sides changed, Bob's rule is the newer version that
    satisfies both. He left the other cases to the spec, which now gives them:
    - a list (a dependency's features, the workspace members) takes both sides' items;
    - a dependency one side removed and the other changed stays, with the change;
    - any other value takes the side under which the merge compiles (`cargo check`), or the later-approved squash's
      side when both do.
  - The landing record names the resolution, and G7 tests the batch as usual. §7 step 3 says such a conflict is not
    a G5 finding. The G6 row in §12 and §20 point 3 match.
  - A squash that also conflicts in another file still goes back, for that file.
  - Why those three cases: each keeps both sides' intent where both can hold. Where they cannot, the merge that
    compiles wins, and G7 still tests it.
- **What it replaces:** ADR 0020's rework behaviour (moving idle folders, and exit 3 for a running lead).
