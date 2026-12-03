# 0060: On a remote validation tier, G9 runs the tier's own suite and holds no receipts

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj #24043 (answered in #24055), which brought creator #24040.
  Creator and Orc both picked this candidate.
- **What changed in the spec:**
  - SPEC-tatertot-stage5 §2, G9 gets a bullet, "A remote validation tier". G9 reads ccjin's receipts off the clone's
    disk, so they come back only from a tier on this machine. Until G9 can bring receipts back from a remote host, a
    ccjin team whose validation tier is remote (`[land.alphallm]`) runs the tier's own suite there at G9, as a team
    without ccjin does, and holds no receipts from it.
  - SPEC-branch-flow-v5.5 §10 step 3 gets one sentence that points to it.
- **Why:**
  - **Moot published with no check after it.** From 18:40 on 12-02, every moot validate-run ended with "ccjin
    receipts come back only from a local tier ([land.validate]); validation not run". That is
    `bin/land_v55/core/validation/ccjin_validate.py:12-14`. Moot's validation runner had restarted on code that
    refuses a remote tier. Until 18:11 the old runner had run the suite on alphaLLM. A publish with no check after it
    costs more than a check that leaves no receipts.
  - **No spec line forbade the suite.** "Never the tier's suite" is in land's docstring
    (`ccjin_validate.py:3-4`), not in stage5 or v5.5. Stage5's G9 assumed a validation host whose clone the landing
    tool can read, and said nothing about a remote one. v5.5 §10 step 1 already sends each new origin commit to
    alphaLLM.
  - **Nothing of Bob's is decided here.** ADR 0029 keeps the remote ccjin tier, receipts from a remote host, for Bob,
    and this builds none of it.
- **Not chosen:**
  - **Making moot's tier local** (`[land.validate]` with `local = true`). That is setup, and Bob's under ADR 0029. It
    would also move moot's validation onto this Mac, which was at load 240.
  - **Building the remote ccjin tier now.** That is Bob's (ADR 0029).
  - **Leaving G9 off for a remote tier until then.** A publish with no check after it is the fault this fixes.
