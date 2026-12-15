# 0156: the gates under Jin 2.0

- **Status:** accepted, not built. Dan's land lane builds it as J6 of the 2026-12-13 Jin and Ting plan
  (`PLAN-jin-ting-parallel-2026-12-13.md`). A repository's gates switch at its J7, once its recording has completed.
- **Date:** 2026-12-14
- **Who decided:** Bob approved SPEC-jin-2.0 on 2026-12-13 (draft 25, "his go on the house-rule plan"). It includes
  SPEC-jin-2.0-detail-rules, whose §10 "Gates" names Dan's land rewrite file by file. Kong asked for the flow's side
  (zonetool #34585, Orc-Dan #34588). The designer folds it into SPEC v5.5 here.

## What changed in the spec
- **§1 principle 8, "Through ccjin only":** tests go through `ccjin run` before a team's switch, and `ccjin prove` after.
- **§1 principle 8 gains "Under Jin 2.0":**
  - **When the gates switch:** once the repository's recording has completed with no oversized unit left.
  - **The switch is per team** (creator #34732, from SPEC-jin-2.0 §12; Orc-Dan #34741):
    - the key is `[land] jin = 2`, read by `dan.manifest.landing.jin2`, and an absent key means Jin 1;
    - creator sets it when the team's recording completes;
    - land keeps the Jin 1 gate path for each team without the key, and deletes it when the last team switches;
    - so J6 publishes when it is ready, with both paths.
  - **The calls:**
    - `ccjin prove --base <zone tip>` for a request, at G1 and after every move;
    - `ccjin prove` at the publication tip in the integration worktree, then `ccjin proven <exact publication tip>`
      before publishing;
    - bisection reads `proven` only;
    - every other test run is a `ccjin prove` in its folder.
  - **The exits:** 0 passes, 1 fails, 3 is a refusal to the lead, 4 goes to creator, and 5 is repeated once and fails
    on the second.
  - **What goes:** levels, groups, check lists, retries, flaky reruns, remote suites, receipt files and receipts
    commits, and copies of outcomes. Land keeps result ids only.
  - **The Jin 1 lines elsewhere in SPEC v5.5** (receipts, covers, `--fresh`, levels, receipt conflicts, G9's suite)
    hold only for a team that has not switched. They are removed once every team has switched.
- **§1 principle 8's rule-19 exception** is not needed under Jin 2.0, since Jin's own pick makes it.
- **§5 step 2** gains "Under Jin 2.0":
  - the join's G1 is `ccjin prove --base <zone tip>`;
  - Jin's registrations make rule 19's pick, test by test;
  - exit 3 is the hard error of ADR 0153.

## Why
- SPEC-jin-2.0 replaces receipts, covers, levels, `fresh`, flaky reruns and Ting-based selection (§16). The gate calls
  and exits are set in its §12 and in the detail rules' §10. SPEC v5.5 described only Jin 1, so Kong found code with
  no spec line at each J6 squash (#34458, #34585).
- One bullet that governs a switched team is enough for J6 and J7 to build to. Rewriting every Jin 1 line now would
  leave no text for the teams that have not switched yet.

## Left to Bob
- **Global rule 11's validation line** says "all the RITs again as a safety net". **Rule 16** says to run tests with
  `ccjin run --`. Under SPEC-jin-2.0, no gate runs a whole suite again (rule 4, "No reruns"; the detail rules delete
  `cmd_validate_suite.py`), and `run` is gone. The rules' wording is Bob's to change. Both are on the designer's
  next-review list.

## Left to others
- **G4 and zone-check's base:** the folder each runs in is named here, but the `--base` each passes is not. Land
  chooses it in a `Chose:` line.
- **Zonetool's interface under Jin 2.0** (`ports.jin`, submit queuing a prove job, `covered` through `tests-for`, and
  BROKEN 3 for a gone Jin job with no runner): the docs seat writes it into zonetool's SPEC after landing (§26,
  ADR 0144).
