# slow#4: zone's zit set ran 18.2 min of Stage 2 tests

Orc-Codeteam-jj, 2026-11-14 19:1x. Follow-up slow#4 (codeteam #2658), opened for zone orc on the set
agent-a042e8ac351386f67 (zit-none-passes) + agent-a1b0249becfc06293 (zit-runs-zits) + zit-widen-calls, Stage 2 at
commit 367b5b3, which is built on main 5390414. R-26's limit is 15 min; the run took 1095 s, so it was 195 s over.
This report changes no rule. The designer reviews it. It follows docs/reports/slow-3.md (slow#3), which is on
landing and not yet on main, and the causes are the same.

## What the set changed
`git diff --stat 5390414 367b5b3` (zone's two orders): 15 files, +801 -29. Code in zone's walls: bin/codeteam-land,
bin/land_v55/cmd_zit.py, bin/land_v55/zit_passes.py, bin/zone-tool, share/codeteam_jj.py. Five tests/unit files:
land-v55-cmd-zit.py, land-v55-orc.py, land-v55-remove-joined.py, land-v55-zit-passes.py (+328) and
test_zone_tool_no_tests.py (+100). In zone/tests: integration/test_zone_tool_no_tests.py (+64), test_codeteam_jj.py and
zone-test-one.sh. zone/docs: CHANGELOG.md and INTERFACE.md. zit-widen-calls (9896bf2) adds 3 lines to one
tests/integration file, land-v55-landing.py: the expected jj calls of one test.

## Where the 1095 s went (land/slow-tests.json, slow#4)
| Step | Run s |
|---|---|
| integration tests (tests/integration) | 346 |
| unit tests (tests/unit) | 229 |
| tests cli (its lane's test) | 206 |
| tests zone (zone) | 129 |
| tests zone (zone) | 124 |
| tests v2 (v2) | 61 |

## Why
1. **tests/integration ran 346 s with no new test in it.** The set changes one expected list there. On the last
   four rechecks (land/integration-results.jsonl:100-103, 17:06 to 18:36) the step ran 299, 282, 347 and 284 s
   (`ran`; with queuing, 303.1, 317.1, 451.7 and 299.0 s elapsed). It is all of tests/integration on every landing, not the RITs for the interfaces the set touches.
2. **tests/unit ran all of the folder (229 s).** The set does change tests/unit files, but the step runs every file
   there, not only the changed files' tests.
3. **zone ran twice (129 + 124 s):** its unit step and its integration run. Its integration run repeats its ZUTs.
4. **cli (206 s) and v2 (61 s) ran their whole suites** because the set reaches them, though it changes neither.

These are rows of the Stage 2 table in `design/Orc-Codeteam-jj/ledger/reports/test-kinds-nesting-2377.md`. Item 1
here is its row 4 (repo integration step), item 2 its row 2 (repo unit step), item 3 its rows 1 and 3(a) (unit step;
an integration batch that repeats the zone's ZUTs), and item 4 its row 3(b) (dependent zones' own suites). The landing
tool runs whole suites where rule 11 (R-37) runs only the kind each step is for. That tool is production's, and the items
went to the creator with #2377.

## What follows
- **No rule change.** Rule 11 already says what each step runs.
- Only two things shrink the tests/integration step, as in slow-3.md: the runner selecting only the RITs of the
  interface a landing touches (question 8 to Bob), or Bob moving tests/integration/land-*.py to the zone lane
  (question 6; S-32 keeps them where they are until he answers).
- Until one of those lands, a set of this size will go over 15 min, and each such landing opens a follow-up like
  this one.
- This report closes slow#4 (`land slow-4-report --fixes slow#4`).
