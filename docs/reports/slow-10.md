# slow#10: why cli's Stage 2 step takes 11-14 min (Coord-cli, 2026-11-16)

Order: ledger/orders/slow-10-report.md. Measured by lead afcf6c14 on tree agent-afcf6c14b8983740f (3b47171f), with
one filtered run at 6e9f1603. No code was changed and nothing was committed. Records are listed at the end.

**In one line:** the cli lane test runs the real tests/run.sh about once per real-run.sh ZIT, plus once for
itself: 3+1 at 3b47171f and 4+1 on the current integration. Each run costs about 79 CPU-s and 150-270 s of wall
time. That multiplication is the whole story; the unit tests and pytest are noise.

## Measurements and Causes

### 1. What "tests cli (its lane's test)" runs at Stage 2
- The lane test is teams/codeteam-jj.toml:81:
  `test = '"$CODETEAM_HOME/bin/zone-tool" test-one tests/runtime && if [ "$CODETEAM_TEST_GROUP" != unit ]; then bash tests/run.sh; fi'`.
- `check_integration` (bin/codeteam-land:1801-1826) runs `stage2_steps(team, rec, tests, "integration")`, and
  `team_env` (:2562) sets `CODETEAM_TEST_GROUP=integration`. `zone_tests` (:2431-2435) submits the lane test under
  the key `'lane cli test-group=integration'`.
- With `CODETEAM_KINDS_BY_NAME=1`, `test-one tests/runtime` runs only tests/runtime/integration/*, and Stage 2
  runs no unit step (D495).
- So a cli-changing landing runs **the tests/runtime/integration ZITs, then the whole tests/run.sh with no
  selector**.
- A landing that reaches cli through its dependencies runs the same lane test with
  `CODETEAM_RIT_SELECTOR=rit_` (share/codeteam_rit_steps.py:22-26).

### 2. Measurements
All runs went through zone-tool; run.sh ran from a $TMPDIR copy.

| Run | Wall | CPU | Load at start | Record |
|---|---|---|---|---|
| tests/runtime unit (--durations=10) | 9 s job (pytest 6.19 s); 457 passed | 4.9 s | 67.7 | .test-record-0116ed59a0d8.json |
| tests/runtime integration (--durations=0); 18 tests | 513 s | 224.8 s | 68.5 | .test-record-db4447751533.json |
| tests/run.sh whole, no selector, timestamped copy | 154 s; 314 passed | 79.3 s | 72.2 | .test-record-24e17e439367.json |
| test_run_sh_real_selector.py and test_picks_a_case_chain.py, 6e9f1603's code (filtered; see the note below) | 887 s | 314.4 s | 56.1 | .test-record-3969d7bee0d4.json |

Note on .test-record-3969d7bee0d4: its `commit` field reads 3b47171f, because zone-tool records the HEAD of the
tree the job was submitted from. The job then ran an untracked extract of 6e9f1603, made with `git archive | tar`
under the scratchpad. The record's key is 'slow10 6e9f1603 test_run_sh_real_selector.py test-group=integration',
and its log names tests that exist only at 6e9f1603: `test_real_run_sh_with_unknowable_names_is_not_skipped` and
every case in test_picks_a_case_chain.py. At 3b47171f, tests/runtime/integration holds only
test_run_sh_real_selector.py and test_run_sh_selector.py (`git ls-tree 3b47171f`). So the run is of 6e9f1603's
code, and the record's commit field names the tree it was submitted from, not the code it ran.

- **Unit tests:** not a cost; the slowest take 0.10 s or less.
- **Integration group at 3b47171f:**
  - test_run_sh_real_selector.py took about 509 s: `deep_selected_check_gets_setup_chain` 190.1 s,
    `runs_only_the_named_check` 168.4 s, `selected_check_gets_unselected_setup` 149.5 s, and the two no-match
    cases 0.5 s each.
  - test_run_sh_selector.py took about 2 s in all.
- **The same file at 6e9f1603:**
  - `runs_only_the_named_check` 268.5 s;
  - `selected_check_gets_unselected_setup` 242.3 s;
  - `with_unknowable_names_is_not_skipped` 200.3 s;
  - `deep_selected_check_gets_setup_chain` 174.0 s;
  - test_picks_a_case_chain.py: 0.05 s or less per case.

run.sh by region (in seconds):

| Region | Seconds |
|---|---|
| setup | 1.5 |
| layout (init alone 9.9) | 12.5 |
| launch and roles | 23.4 |
| features | 21.8 |
| watch | 16.6 |
| sleep | 2.3 |
| lab | 6.8 |
| TF1 | 5.2 |
| integrate --picks | 12.5 |
| push-up walls | 18.4 |
| teardown, jj init and self-tests (zone-guard.sh 12.5; codegraph-first.sh 2.5) | 32.4 |

There is no single hot spot: about 300 cases at 0.3-3 s each, mostly bin/codeteam calls.

### 3. Top costs
- **A. Each real-run.sh ZIT costs one whole run.sh.**
  - CPU per ZIT: 75 s at 3b47171f and 78.6 s at 6e9f1603, against 79.3 s for one whole run.
  - The 45 step bodies and run.sh's top-level code always run; a selector skips only the cheap check bodies.
  - The selector also adds about 308 starts of picks.py at about 45 ms each: about 14 s per run.
- **B. How many run setup.**
  - At 3b47171f, 3 of 5 cases run setup.
  - At 6e9f1603, all 4 do. check_names returns None for the case names written at two run.sh lines (6e9f1603):
    - :810, `zone-tool covered ran … (DATA_DIR=$R/data)`; `$R` is a runtime global;
    - :1001, the ROW helper's `walls table: … (push-up $pv, guard $gv)`; `$pv` and `$gv` are printed by
      push_verdict and guard_verdict.

    picks_a_case counts None as picked.
  - In all, 8 names: 2 name lines, with :1001 reached by 7 ROW calls (run.sh:1005, 1006, 1008, 1009, 1010, 1012
    and 1013 at 6e9f1603), so 7 + 1. An earlier version said 21 ROW calls and 22 names. That figure came from the
    a7ded7e0 lead's hand-back and was not checked; Kong #4279 counted 7.
  - The `$(woke "…" "…")` names at :664/675/687/702 take two literal arguments and are not among them. An earlier
    version of this report cited them by mistake (Kong #4272).
  - Probe: `picks_a_case.py rit_ tests/run.sh` exits 1 at 3b47171f and 0 at 6e9f1603.
- **C. run.sh runs repeatedly at Stage 2.**
  - A cli-changing landing at 3b47171f runs 4 run.sh-equivalents: 667 s measured, which matches 714 s and
    811 s in the landing history.
  - At 6e9f1603 it runs 5: about 1040 s (~17 min) for the cli step alone.
  - A landing that reaches cli through dependencies used to exit its rits step at once. It now runs one
    full-setup run.sh: about 150-270 s more per such landing.
  - No dependent lane runs run.sh.
- **D. tests/integration (Nagatha's).** `reaching_tests`, run read-only at 3b47171f, selected the whole folder (60
  scripts) for each of the two measured change sets: the a85257d3 and a7ded7e0 work orders' files. It selected 58
  of 60 for bin/codeteam alone and the same for run.sh. The flagged landings spent 404-492 s there.
  - Why: share/codeteam_reaching_tests.py:86-87 returns None, which runs the whole folder, when any changed file is
    neither one of the folder's tests nor named by any file. For a7ded7e0, each of these gives None on its own
    (Kong #4321):
    - tests/runtime/integration/test_picks_a_case_chain.py;
    - tests/runtime/integration/test_run_sh_real_selector.py;
    - tests/runtime/integration/test_run_sh_selector.py;
    - tests/runtime/test_check_names.py;
    - tests/runtime/test_picks_a_case.py.

    check_names.py alone gives 58 of 60.
  - Some tests/runtime files are named: tests/integration/test_kept_branches_detached.py:4 names
    tests/runtime/test_kept_branches.py, and test_tmux_add_terminal.py:9 names tests/runtime/test_tmux_add.py.
    reaching_tests reads each tracked file's text (:75-78), and `_named` (:29-49) scans all of it for paths, base
    names and imports. Earlier versions of this paragraph said that nothing names a tests/runtime file (Nagatha
    slow-10-report#5), then that only docstrings are read (Kong #4321). Both were wrong.
- **E. How the flag counts.** The flag sums each step's run seconds, not Stage 2's wall time: slow#10's
  `total_s` of 1136 is 714 + 422 (land/slow-tests.json). Running steps side by side therefore does not help
  R-26.
- **Load:** averages ran 52-74 throughout. That is context, never the cause (rule 11); the CPU-s ratios hold
  whatever the load.

## Can We Support This?
- **cli's half: yes, with no rule change.** Options 1 and 2 below take the cli step from ~1040 s to roughly
  330-420 s (about 160 CPU-s), and the rits step back to about 1 s.
- **Stage 2 as a whole stays near the line** while tests/integration runs whole for every cli change (404-516 s).
  Getting reliably under 15 min also needs Nagatha's or zone's reach work.

## Missing Pieces
1. **One shared real run.sh for the ZITs** (cli; no rule change).
   - A module-scoped real run.sh, with one selector, asserts all on one output: the setup chain present, only the
     named case reported, unpicked bodies never run.
   - The scratch-runner cases in test_run_sh_selector.py already cover the per-selector logic.
   - Saves about 450-650 s of wall time and about 235 CPU-s per cli Stage 2.
2. **run-sh-literal-names** (Orc #4243; cli). Make the unknowable names literal, so that `rit_` and no-match
   selectors exit before setup again.
   - Saves 150-270 s per landing that reaches cli through dependencies, and one ZIT run.
   - The `with_unknowable_names_is_not_skipped` expectation changes with it.
3. **Per-case fixtures in run.sh** (cli; large). Each step names the cases that need it.
   - Takes a selector run from ~79 CPU-s to a few seconds.
   - Only worth it if 1 and 2 are not enough.
4. **Real-run.sh ZITs to validation.** Needs a ruling: rule 11 says these are ZITs. It would save 510-890 s.
5. **tests/integration reach** (Nagatha for the folder; zone for share/codeteam_reaching_tests.py). For the two
   measured change sets the whole folder was selected; bin/codeteam alone, or run.sh alone, selected 58 of 60. The
   whole-folder cases come from reaching_tests.py:86-87: a changed file that no file names runs the whole folder
   (see D).

## Execution Order
1. Option 2, run-sh-literal-names: already planned, and it undoes the 6e9f1603 rits regression.
2. Option 1, one shared real run.
3. Measure the next cli landing. If it is still over: option 5, then option 3.
4. Option 4, only on a ruling from Bob.

## Owners and Timing

| Option | Owner | Rule change | Saving (est.) |
|---|---|---|---|
| 2 literal names | cli (Orc #4243) | no | 150-270 s per landing reaching cli through dependencies; ~200 s in the ZITs |
| 1 one shared real run | cli | no | 450-650 s per cli Stage 2 |
| 3 per-case fixtures | cli | no | ~75 CPU-s per selector run; a large job |
| 4 ZITs to validation | designer, then cli | yes (rule 11) | 510-890 s |
| 5 tests/integration reach | Nagatha / zone | no | part of 404-516 s |

## Records and sources
- **Records** are in /Users/bob/devlop/team-codeteam-jj/wo/cli/agent-afcf6c14b8983740f/:
  - .test-record-0116ed59a0d8 (unit);
  - .test-record-db4447751533 (integration);
  - .test-record-24e17e439367 (run.sh);
  - .test-record-3969d7bee0d4 (6e9f1603 file).
- **Scratch:** workcrews/cli/scratchpad/slow10/ (runsh.log, the timestamped run.sh output).
- **Sources:** land/slow-tests.json; land/wo/agent-a85257d39d31c1112.landed.json;
  land/wo/agent-a7ded7e0c3f57356c.landed.json.
- **Guard refusals during measurement**, reported as asked: a git commit in a scratchpad repo (R-1); git archive
  -o into the scratchpad; Write into the scratchpad from the worktree. The lead worked around none of them; it
  extracted with `git archive | tar` instead.
