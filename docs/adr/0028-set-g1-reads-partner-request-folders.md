# 0028: A set member's join runs G1 against its partners' open request folders

- **Date:** 2026-11-30
- **Who decided:** Bob made the rule (creator #21754 (2), required): "a member's G1 check after the join runs on all
  members' joined work, or the tool lets the second member join first, so a set whose members only compile together
  can pass". Land built it as set-g1-all-members (land #22203). Designer-CodeteamJJ wrote the spec text on
  Orc-Codeteam-jj's request (#22204), which also recommended it. Bob is asked to confirm the reading below.
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 §17 step 3: a join's G1 merge takes each partner's side, which is:
    - the last committed work of the partner's open request folder in the set, read without snapshotting it;
    - otherwise the partner zone's newest commit.
  - Step 3 also says four more things:
    - a member may join before a partner whose unjoined work it needs, and the partner's later join runs G1 against
      the member's zone;
    - a partner fix committed on a merge with this request's own commits stays out of the partner's side until the
      partner joins again;
    - the sides are read once per join;
    - the existing same-scope rule for a standing G1 pass is unchanged.
  - Step 2: after a join puts the folder on a new merge, that merge's partner sides are step 3's.
- **Why:**
  - In HTao's set, engines' G1 on the merge failed on five literals that sat in cli's unjoined folder, so neither
    member could join first. G1 against the partner zone alone can never pass for changes that only compile together
    while both are unjoined.
  - Reading the partner's committed folder work is the second branch of Bob's rule in effect: the member whose G1
    needs it joins first.
  - Safety is not lost:
    - the partner's own join still runs G1 against the member's zone;
    - G4 runs on the merge of the partner zones (step 4);
    - the set lands and goes back whole (step 6).
  - The partner fix left out (step 3) cannot be helped. Including it would bring the joiner's own commits back into
    its merge. The partner's next join tests it against the joiner's zone.
- **What it replaces:** step 3's "each partner zone's newest commit" for the join's G1 merge.
