# 0030: A squash and a zone move refuse conflicted commits

- **Date:** 2026-12-01
- **Who decided:** Bob, through creator #22242 (approved 12-01, required). Written into the spec by Designer-CodeteamJJ
  on Orc-Codeteam-jj's request (#22245).
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 §7 step 1: a squash, a rework included, is refused while any commit it takes is one jj
    marks as conflicted (`conflicts()` over those commits), or while its tree holds a `.jjconflict-*` path. The refusal
    lists the files to resolve. No gitignore hides those paths.
  - §9 step 3: the Stage 6 zone move is refused the same way, for the commits it moves and the tree it would leave.
    The zone stays where it was and is told the files to resolve.
- **Why:** in aimodel #21704, a zone move left about 4,000 `.jjconflict-base` and `.jjconflict-side` paths in
  training's tree, and nothing stopped a squash that held them. Kong caught it in review. Those folders are how jj
  stores an unresolved conflict, so the fix goes on the cause: the conflicted commit is refused, and the path check is
  the backstop. A gitignore would hide the symptom and let the conflict land.
- **What it replaces:** nothing. The spec had no rule for a conflicted commit before G6, which already sends a
  conflicted merge back (§8 step 1).
