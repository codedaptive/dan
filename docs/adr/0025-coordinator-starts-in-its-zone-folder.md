# 0025: The zone coordinator starts in its zone folder

- **Date:** 2026-11-30
- **Who decided:** Bob, approved and required, through creator #21344 item C (2026-11-29 14:11): "start each
  coordinator seat's CodeGraph with its zone folder". Runtime builds it as zone-coord-cwd-zwt (Orc-Codeteam-jj
  #21352); loop's riders follow from it (Orc-Codeteam-jj #21377). Kong found no spec text for the riders (#21767), and
  Orc-Codeteam-jj asked for it (#21770). Written by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-branch-flow-v5.5 §3, after the folders table.
  - The zone coordinator's session starts in its ZWT.
  - A session resumes its earlier conversation only when that conversation's transcript is under the real path of
    its launch folder. Otherwise it starts fresh, from its handoff.
  - The check that its role files are rendered before it starts is made in its launch folder.
- **Why:**
  - A session's CodeGraph answers for the checkout it starts in, and the coordinator's work is in its ZWT (§6, Stage
    3).
  - Claude Code finds a transcript by the folder a session runs in. After the move, a coordinator's recorded
    conversation sits under its old folder, so a resume there would fail. A fresh start from the handoff is what
    works.
  - The roles check looked in the lane's own folder (`lane_dir`). A session started in the ZWT reads its `.claude` from the
    ZWT, so the check has to look there.
- **What it replaces:** nothing in the spec. The coordinator's launch folder was not stated before.
