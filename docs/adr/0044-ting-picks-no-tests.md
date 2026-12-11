# 0044: Ting picks no tests; ccjin's covers do

- **Date:** 2026-12-02
- **Who decided:** Bob, 2026-12-02, through creator #23385, after an outside review of Ting: "Ting guides
  investigation; it does not decide which tests run until its answers are proven complete." Designer-CodeteamJJ wrote
  it into the spec and applied the same words to `--reach`.
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 §21 step 5, "Test selection": the tests come from ccjin's declared coverage on every ccjin
    team, and no longer from Tessera (`ts affected <changed files>`). Tessera stays in step 3's post-publish checks as
    information (the public symbols a squash changed, and their callers), and is never a reason to skip a test.
  - SPEC-tatertot-stage5 §1, §3 and decision 4: `--reach`, which runs only the tests Tessera names, is used by no gate
    until Tessera's answers are proven complete. After that it is still limited to the integration level.
- **Why:** an outside review of Ting found that its answers are not yet proven complete. A test it fails to name
  would go unrun. ccjin's declared covers are written with each check and are hashed into its receipts.
- **Built so far:** nothing. No code calls `ts affected`, and ccjin has no `--reach` in any build yet. The CodeGraph
  `affected` calls in the preflight lookup and in G7's owner zones use another tool, and §21 step 5 never covered
  them.
- **Not chosen:** leaving the `--reach` lines as they stood ("may be used only at the integration level"). They would
  have let Ting pick a batch's integration tests, which is what Bob's words rule out.
