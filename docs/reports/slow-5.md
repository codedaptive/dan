# slow#5: zone's withdraw tidy ran 18.3 min of Stage 2 tests

Orc-Codeteam-jj, 2026-11-14 20:4x. Follow-up slow#5 (codeteam #2723), opened for zone orc on zone's work order
agent-aca81538687b19884, Stage 2 at commit 2349f96. That commit is built on main 3139b3c. R-26's limit is 15 min; the
run took 1099 s, so it was 199 s over. This report changes no rule. The causes are the ones in docs/reports/slow-4.md
(slow#4), which is on landing at 3ba20c6 and not yet on main.

## What the work order changed
`git diff --stat 3139b3c 2349f96`: 8 files, +153 -155. bin/land_v55/__init__.py, cmd_squash_withdraw.py and a new
drop_fixes.py; two tests/unit files (land-v55-drop_fixes.py +86, land-v55-squash-withdraw.py); zone/docs CHANGELOG.md
and INTERFACE.md; and the deletion of zone/tests/integration/test_jj_withdraw_real.py (-139). Nothing in
tests/integration.

## Where the 1099 s went (land/slow-tests.json, slow#5, run_s)
| Step | Run s |
|---|---|
| integration tests (tests/integration) | 326 |
| unit tests (tests/unit) | 233 |
| tests cli (its lane's test) | 205 |
| tests zone (zone) | 100 |
| tests zone (zone) | 92 |
| tests zone (zone) | 89 |
| tests v2 (v2) | 54 |

## Why
- **tests/integration ran 326 s and the work order changes nothing in it.** The step runs the whole folder on every
  landing.
- **tests/unit ran the whole folder (233 s)** for two changed files.
- **zone ran three steps (281 s together)**, and **cli (205 s) and v2 (54 s) ran their whole suites**, though the work
  order changes neither cli nor v2.

These are the rows of the Stage 2 table in `design/Orc-Codeteam-jj/ledger/reports/test-kinds-nesting-2377.md`
that slow-4.md maps, items 1 to 4: the landing tool runs whole suites where rule 11 (R-37) runs only the kind each
step is for. That tool is production's, and the rows went to the creator with #2377.

## What follows
- **No rule change.** Rule 11 already says what each step runs.
- As in slow-3.md and slow-4.md, only question 8 (the runner selects the RITs of the touched interface) or question 6
  (Bob moves tests/integration/land-*.py to the zone lane) shrinks the tests/integration step. Until then, landings
  like this one will keep opening follow-ups.
- This report closes slow#5 (`land slow-5-report --fixes slow#5`).
