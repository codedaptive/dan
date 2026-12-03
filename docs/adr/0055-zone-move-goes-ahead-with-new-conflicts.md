# 0055: A zone's move goes ahead when its conflicts arise on the new origin

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on creator #23908 (mail watch, acting for creator while Bob is away). That
  request came back as required under Bob's approval of creator #22242 (12-01), and left the choice of route to the
  designer. Coord-data proposed this route. Orc-Aimodel #23798 and #23859, and Orc-Tessera #23839, reported the case.
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 §9 step 3. A move is now refused only when a commit it would move is already conflicted,
    or when the zone's tree already holds a `.jjconflict-*` path. A commit that is clean before the move and
    conflicted on the new origin no longer refuses it. The move goes ahead, jj records the conflicts, and the
    coordinator is told that the zone moved, with each conflicted commit and its files. The message says which
    happened: moved with conflicts, or not moved and why. A zone refused for conflicts it already held is moved at
    the tool's next pass once they are resolved.
  - A new bullet in §9 step 3, "Resolving a zone's conflicts":
    - A lead resolves the conflicts in a request folder cut from the zone, each in the commit that holds it
      (`jj new <commit>`, resolve, `jj squash`), and runs G1 for the files it resolved.
    - The coordinator cuts the zone's other requests after the resolution.
    - The emptied folder is removed, and the zone's bookmark stays on the resolved commits.
  - §22 step 5 (the hotfix's moves) follows §9 step 3:
    - A zone whose commits would be conflicted on the new base moves with its folders.
    - The **held back** notice also covers a folder that sits on its zone's conflicts.
    - The **conflict** notice covers only a folder's own conflicts.
  - §7 step 1 is unchanged: a squash still refuses any conflicted commit it takes, and any `.jjconflict-*` path.
- **Why:**
  - **The refusal left no way out.** The conflict existed only on the new origin, in the tool's trial copy. The zone
    stayed on the old base:
    - a request folder is cut at the zone's tip, on the old base;
    - a fix folder is cut at the old commit;
    - `squash` refuses a zone that is not on the base.
    So nobody could reach the conflict to resolve it. aimodel's training and data sat on the old base after the 12:54
    publish of 12-02, and Tessera's orchestrator got its own zone out only by moving it by hand, against the tool.
  - **Bob's words (creator #22242) refuse commits jj marks as conflicted, `conflicts()` over the commits.** Before a
    move, the commits it takes are clean, so the trial on the new origin was the designer's reading, not Bob's rule.
    The refusals he named stay: a conflicted commit (already conflicted, for a move) and a `.jjconflict-*` path.
  - **The cause in aimodel #21704 was a squash holding a conflict.** The squash refusal (§7 step 1) still stops that,
    so no conflict leaves the zone.
  - **Stage 2 already works this way.** A conflicted join is recorded in the commit and goes back to its owner, who
    resolves it where it sits. A zone's move now does the same, with the zone's coordinator as the owner.
  - **Resolving in the commit that holds the conflict** is how jj resolves: the commits above follow it. The squash
    needs it, since it refuses any conflicted commit it takes, not only a conflicted tip.
- **Not chosen:**
  - **Keep the refusal and give the zone a resolve folder holding copies of its commits on the new origin**
    (`jj duplicate`, as the trial makes them). That needs a second kind of join, one that moves the zone's bookmark
    sideways onto copies. jj links those copies to nothing in the evolog, so Stage 2's record of the originals each
    squash carries could not see them. It is more machinery for the same result.
  - **Drop the move's refusal altogether.** Bob named the move in creator #22242. Moving a commit that is already
    conflicted would stack a second conflict on the first.
- **What it replaces:** ADR 0030's "and the tree it would leave" for §9 step 3, as far as a conflict that only the new
  origin would make. The rest of ADR 0030 stands.
