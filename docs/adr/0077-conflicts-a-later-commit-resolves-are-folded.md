# 0077: Conflicted commits that a clean tip already resolves are folded into it

- **Date:** 2026-12-03
- **Who decided:**
  - Coord-testing asked (aimodel #24610), and creator's mail watch passed the question on (#24804 (3)).
  - Orc-Codeteam-jj recommended that a clean tip be enough, and named folding as the alternative (#24807).
  - The designer chose the fold. Land builds both refusals' messages, the move's (`bin/land_v55/report_moved_zone.py`)
    and the squash's. (Corrected 2026-12-03: this line first said shared builds the move's; land #25147.)
- **What changed in the spec:** SPEC-branch-flow-v5.5, two places.
  - **§9 step 3** gets a bullet under "Resolving a zone's conflicts". When the zone's tip is clean and older commits
    stay marked conflicted, the move and the squash still refuse the zone. The commits are folded into the tip with
    one command, `jj squash --from '<oldest conflicted commit>::<tip>-' --into <tip>`.
    - The fold is made before the zone's other requests are cut, or once its open folders have joined.
    - Both refusals name the fold when the tip is clean.
  - **§7 step 1** says the squash's refusal names the fold in that case.
  - The refusals themselves are unchanged.
- **Why:**
  - **The case.** aimodel's zone/testing has a clean tip, 4c9aa412. Twelve older commits stay marked conflicted,
    because a later commit resolved the files in its own tree. Every pass said "not moved: conflicts to resolve".
  - **Resolving them one by one is the wrong tool.** "Resolving a zone's conflicts" resolves each conflict in the
    commit that holds it, which is twelve resolutions of conflicts already resolved at the tip.
  - **Folding loses nothing that lands.** The tip's tree does not change, and the zone's squash would fold those
    commits the same way (§7 step 1).
  - **The refusal is Bob's own rule.** Bob approved on 12-01 that the squash and the move refuse any commit jj marks
    as conflicted, with `conflicts()` over the commits (creator #22242). Letting a clean tip through would change that
    rule while he is away, so the question is kept for his return. The fold is one command and keeps the rule.
- **Not chosen:**
  - **A clean tip as enough for the move and the squash** (Orc-Codeteam-jj's recommendation). It changes Bob's 12-01
    rule.
  - **Resolving each conflicted commit in turn.** It is twelve resolutions of work already resolved.
