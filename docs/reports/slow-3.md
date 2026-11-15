# slow#3: withdraw-command-tests ran 15.8 min of Stage 2 tests

Orc-Codeteam-jj, 2026-11-14 18:0x. Follow-up slow#3 (codeteam #2598), opened for zone orc on work order
withdraw-command-tests, Stage 2 at commit 40e18f1. R-26's limit is 15 min; the run took 951 s, so it was 51 s over.
This report changes no rule. The designer reviews it.

## What the work order changed
One new file: `tests/integration/test_land_v55_squash_withdraw.py` (+160 lines, 7 tests). These are Nagatha's
real-jj tests of squash withdrawal at the command boundary. They are in tests/integration because Nagatha wrote
them: S-32 items 2-3 send real-file tests of the landing commands to her, and tests/integration is hers. The work order is on main 102daf1, so it already carries cli's slow#1 fix.

## Where the 951 s went (land/slow-tests.json, slow#3)
| Step | Run s | What it ran for a one-file test change |
|---|---|---|
| integration tests (tests/integration) | 346 | every file in tests/integration: the new file plus 41 others (42 files at 40e18f1) |
| tests cli (its lane's test) | 221 | cli's tests/runtime and tests/run.sh |
| unit tests (tests/unit) | 210 | all of tests/unit; the work order touches no tests/unit file |
| tests zone (zone) | 120 | zone's suite in group integration, its ZUTs included |
| tests v2 (v2) | 54 | v2's suite in group integration, its ZUTs included |

## Why
1. **The new file costs about 45 s.** Nagatha's own run of it: "7 passed in 44.88s" (record d631c49ec3d3 in her
   tree). Each test builds real jj repositories, as an integration test should, so this is the right group and not
   a defect.
2. **tests/integration was already close to its 300 s budget without the new file.** On the last four rechecks
   (land/integration-results.jsonl:98-101, 14:25 to 17:29) it took 284.3, 359.4, 303.1 and 317.1 s elapsed, queuing
   included (31, 115, 3 and 34 s queued). The two later rows record run time on its own: 299 and 282 s. The 45 s
   took a step that runs about 280-300 s to 346 s.
3. **Most of the 951 s is not about this change.** It is the landing tool running whole suites, as set out in
   `design/Orc-Codeteam-jj/ledger/reports/test-kinds-nesting-2377.md`, items 2-4:
   - all of tests/unit runs on every landing (210 s here);
   - each reached zone's integration run repeats its ZUTs (zone 120 s, v2 54 s);
   - all of tests/integration runs, not only the RITs for the interface the change touches (rule 11, RIT).

   On rule 11, a landing that adds one RIT file would run only the RITs of the interface it touches.
4. **cli's slow#1 fix works.** The cli step fell from 379-401 s (slow#1, slow#2) to 221 s.

## What follows
- **No rule change.** Rule 11 (R-37) already says what each step should run. Items 2-4 are the landing tool's
  (production's, process). They went to the creator with #2377 and are team codeteam's to build.
- **Nagatha's 300 s budget for tests/integration** (integration-budget-2161) was exceeded in elapsed time (queuing
  included) on three of the four rechecks above: 17:00, 17:06 and 17:29 (rows 99-101; 14:25 was 284.3 s). In run time it was at 299 and 282 s, and this work order took it to 346 s. Her queued work adds more real tests (zit-real-tests, run-sh-rits). Zone's move list
  (workcrews/zone/ledger/reports/land-tests-nagatha-move-list.md:4) moves 12 files (10 rows, the last a trio), about 52 ZITs, from tests/unit
  into tests/integration. That grows this step by about as much as it shrinks the unit step. Two things can shrink
  tests/integration (designer's review, slow3-review.md): the runner selecting only the RITs of the interface a
  landing touches (rule 11's RIT line; question 8 to Bob), or Bob moving tests/integration/land-*.py to the zone lane
  (question 6; S-32 keeps them where they are until he answers).
- This report closes slow#3 (`land slow-3-report --fixes slow#3`).
