# slow#14: stop-compact-wait's Stage 2 counted 16.2 min of tests (Coord-zone, 2026-11-18)

Request lead for Coord-zone, work order wo-zone-slow-14 (Orc #5578, codeteam #5576). Follow-up slow#14, opened for
zone orc at 2026-11-18T21:54:02 on work order stop-compact-wait, Stage 2 at 017c4025 (land/slow-tests.json, `id`
"slow#14"). R-26's limit is 900 s; the run counted 970.7 s (`total_s`). This report changes no test, no code and no
rule, and no test was run for it. Every figure below is read from the records named beside it. The build queue keeps
its job logs for 6 h (run/queue.toml `retention_hours`), so the queue logs cited here are gone after about 03:50 on
2026-11-19.

## Short answer
This is the first slow follow-up with both decided fixes in force. D562 (production 7050e46) and D554's union
counting (production c5d06c5, share/codeteam_run_union.py) both ran, and the run still counted 970.7 s, because:
1. **New: the build queue held the zone step for 335 s.** It waited behind team-moot's GeniusLocusKit integration job.
   The two big steps then ran mostly one after the other (391 s of overlap), so the union of their run intervals came
   to 963.7 s. Started together, it would have counted about 725 s (estimate); the two Stage 2 runs before it at the
   same step sizes counted 751.5 s and 708.7 s.
2. **Known (fd9ff949), still growing: both whole-group steps are longer than at slow-13.** Zone's step ran 637 s
   (482 s at slow-13) and tests/integration 718 s (472 s), with 22 test files added between them, and two moved between the folders (sections 2 and 3).
The whole tests/integration folder ran because the batch partner changed a landing-tool module. That is the reach
9f033295 accepts, not a new cause. stop-compact-wait's own test file is a script in that folder and selects only
itself.

## 1. Where the 970.7 s went
017c4025 is a batch commit: its first parent 1c325c30 is "stop-compact-wait (orc)", and 017c4025 adds
"agent-a280b123ded9d2717 (zone)" on top (`git log -1 017c4025`). Both work orders carry the same three test step
rows and records (land/wo/stop-compact-wait.landed.json and agent-a280b123ded9d2717.landed.json, `stage2`;
landed.log:688-689). Changed files: stop-compact-wait changed tests/integration/zone-guard-stop-compact.py only, and
agent-a280b123 changed bin/land_v55/cmd_folder_widen.py, share/codeteam_jj_widen_request.py and two tests/unit files
(`files`).

| Step | ran s | queued s | Queue job | Record | CPU s | Load at start (18 CPUs) |
|---|---|---|---|---|---|---|
| integration tests (tests/integration) | 718 | 8 | 20261118-213749-4eecdb | 5cdab520777b | 189.2 | 209.2 |
| tests zone (zone) | 637 | 335 | 20261118-213749-a8a9f9 | 99c8ee99242d | 233.3 | 252.7 |
| rits cli (its lane's test) | 7 | 1 | 20261118-213749-bfcca7 | a61823a76bb2 | | |

Records: land/stage2-records/stop-compact-wait/*.json (kept at landing, the slow-11 option 3 now in production). Both
big steps used little CPU for their wall time: 189.2 CPU-s in 716 s and 233.3 CPU-s in 636 s (`cpu_seconds`,
`seconds`). The load figures are context only (rule 11).

### How 970.7 s is counted (D554 in force)
`run_union` (production share/codeteam_run_union.py) takes each step as [end - ran, end] and sums the union. All
three steps have `start` 21:37:48.5 (1795059468.5):
- cli: 21:37:51.2 to 21:37:58.2, 7 s.
- tests/integration: 21:37:58.7 to 21:49:56.7.
- zone: 21:43:25.4 to 21:54:02.4.
The integration and zone intervals overlap from 21:43:25.4 to 21:49:56.7 (391.3 s), so their union is 963.7 s. Add
cli's 7 s and the total is 970.7 s, the follow-up's `total_s`. A plain sum would be 1362 s, so D554 did count the
overlap once. It could not do more, because the zone step started 5 min 27 s after the integration step.

### Why the zone step waited 335 s (new)
- Queue job 20261118-213749-a8a9f9 (zone) was submitted at 1795059469.2 and started at 1795059804.63. That is 0.05 s
  after team-moot's job 20261118-212808-ef40bc (`one packages/kits/GeniusLocusKit group=integration`, class land,
  cost 2.69) finished at 1795059804.585 (queue job files, `submitted`, `started`, `finished`, `cost`).
- When it was submitted, two land jobs were running: team-moot's CognitionKit (20261118-212808-09613e, until
  21:40:18) and GeniusLocusKit jobs. This landing's cli and integration steps started 1.3 s and 8.4 s later. The land
  class is guaranteed 2 running jobs and has no ceiling (bin/codeteam-buildq:60, `SHARES`). Past its share, a job
  starts only when its cost fits the budget beside the running jobs (share/codeteam_pool_admits.py). The budget is 8
  (run/queue.toml:3). The running jobs' costs (dev 1+1+1, full 1.79, land 1+2.69 and the rest) left no room for a
  cost-1 job until the GeniusLocusKit job ended.
- The team guarantee (D555, `Runner.next_job`) did not apply: it starts a team's job only when that team has nothing
  running, and from 1.3 s after the submit this landing's cli step, then its integration step, was running.
So the wait is the queue's sharing of its budget across teams, with nothing in a test. R-26 rightly does not count
waiting time, but here the wait moved one parallel step after the other, and the union then counted both.

**The same steps without the wait.** landed.log:676-677 (19:29, zone 672 s and integration 714 s, queued 3 and 40 s)
and landed.log:681-682 (20:14, 665 s and 649 s, queued 45 and 2 s) have steps of this size that started within 45 s
of each other. `run_union` on their rows (computed here, not recorded) gives 751.5 s and 708.7 s. For this run,
starting together would give 7 + 718 = about 725 s (estimate), under 900.

## 2. The integration step: 718 s, the whole folder
- Its command (record 5cdab520777b, `command`) runs `pytest -q tests/integration` and then 45 scripts. At 017c4025
  the folder holds 67 files, 45 scripts and 22 test_*.py (`git ls-tree 017c4025 tests/integration/`), so every file
  ran.
- **Why the whole folder: not new.** stop-compact-wait's changed file is a script in the folder, so it selects only
  itself, and D562 (production share/codeteam_reaching_tests.py:109-112) stops an unnamed test file from widening the
  run. The batch partner's bin/land_v55/cmd_folder_widen.py is named by bin/codeteam-land and
  bin/land_v55/__init__.py (`git grep` at 017c4025). slow-12 found that bin/codeteam-land reaches nearly every
  script, and designer fact 9f033295 rules that running a landing-tool change against nearly the whole folder is
  rule 11's RIT reach. This report did not re-run the selector.
- **Why it is longer: new against slow-13's band.** slow-13 (section 4) put this step at 309-513 s on 11-17. At slow-13's
  run (8e85f321b0) pytest took 266.23 s for 88 tests. Here it took 349.51 s for 100 tests (queue log
  20261118-213749-4eecdb.log:3), and the 45 scripts took the remaining roughly 366 s (40 scripts and roughly 206 s
  then). Added since 8e85f321b0 (`git diff --diff-filter=A`): land-doc-fix.py, land-interface-callers.py,
  land-queue-batch.py, land-queue-priority.py, land-test-move.py, test_codeteam_failure_lines_grep.py,
  test_codeteam_unlanded_commits.py and test_land_validation_files.py (8). land-failing-tests.py came from
  zone/tests/integration (a rename, R064), so it is not an addition. The scripts print no time of their own and
  pytest ran without `--durations`, so no record gives a per-file or per-test time. Not measured.
- landed.log rows on 11-18 show the step rising through the day: 386-434 s before 08:10 (rows 629-638), 547-584 s
  at 13:00-13:50 (rows 653-658), and 648-718 s from 19:03 (rows 674-688).

## 3. The zone step: 637 s, its whole integration group
- **Why it ran whole: not a cause.** The batch carried zone code (bin/land_v55/cmd_folder_widen.py,
  share/codeteam_jj_widen_request.py), so zone runs its own ZIT group, as at slow-13.
- **What took the time.** pytest selected 314 tests and deselected 533, and took 442.50 s (queue log
  20261118-213749-a8a9f9.log:4, :10), 70% of the step. Selection is by folder (share/codeteam_kinds_pytest.py,
  `_select`), so every test under zone/tests/integration ran. The slowest timed scripts: land-v55-seat.py 44.65 s
  (:211), land-v55-jj-withdraw-real.py 21.01 s (:180), land-v55-folders.py 9.07 s (:164), land-v55-guard.py 7.54 s
  (:172). The shell suites skip their clock-heavy checks in this group (R-29 lines, :239-456).
- **Growth: the slow-13 cause, continuing (fd9ff949, not D554 or D562).** At slow-13, pytest ran 233 tests in
  337.31 s and the step 482 s. 14 test files were added to zone/tests/integration since 8e85f321b0:
  test_codeteam_jj_folder_sparse_fs.py, test_codeteam_jj_sparse_list_fs.py, test_commit_record_jj.py,
  test_land_v55_change_layer_changes.py, test_land_v55_folder_seed.py, test_land_v55_folder_widen_real.py,
  test_land_v55_function_ranges_index.py, test_land_v55_g7_tool_check.py, test_land_v55_index_root_fs.py,
  test_land_v55_tm_check_run.py, test_land_v55_tool_check_key.py, test_land_v55_tool_findings.py,
  test_land_v55_unowned_failure_callees.py and test_promote_restarts.py (14). test_land_guard_walls.py came from tests/integration/land-guard-walls-glob.py
  (a rename, R088), so it is not an addition. No per-test time is in any record. Not
  measured.

## 4. Tests that wait on a clock (candidates for validation)
Read at 017c4025. Each one ran in this Stage 2.

| Test | Lines | What it waits on |
|---|---|---|
| tests/integration/zone-guard-stop-compact.py | :62 (called with 0.6 at :97 and 5.0 at :102) | a thread sleeps 0.6 s (5.0 s in the third test) before writing the late reply, and the test joins it (:87) |
| tests/integration/land-term-steps.py | :36-37 | a real `sleep 20` step (stopped by the interrupt) and a step polling up to 600 x 0.05 s for its pid file |
| tests/integration/land-term-steps.py | :50-53 | polls up to 100 x 0.1 s for the stopped step to be reaped |
| tests/integration/test_hang_e2e.py | :93, :102 | a silent child is stopped only after the 2 s hang window (:29), and a child prints for 10 x 0.5 s (:102) |
| tests/integration/test_own_e2e.py | :126 | a stub that runs `sleep 20` (:46) is ended by `/usr/bin/timeout 1` after 1 s |
| zone/tests/integration/disk-and-gate.py | :87 | sleeps 1 s before checking the background trash emptying |
| zone/tests/integration/queue-sweeper.py | :27 | sleeps 0.5 s after the sweep before checking which real `sleep 60` processes (:16, :23) were stopped |
| zone/tests/integration/test_land_v55_slow_publish.py | :66-72 | polls up to 30 s at 0.05 s for a notification line |
| zone/tests/integration/test_land_v55_slow_zit.py | :49-54 | `_notifications` polls up to 30 s at 0.05 s |

- **The order's example has changed.** At base a1b9850f, zone-guard-stop-compact.py polled 20 x 0.1 s for the
  detached child (:74-77). stop-compact-wait replaced the poll: the test now holds a socket as the hook's stdin and
  reads it to the end, which is the detached child's exit (:76-85), so no clock is involved there. Only the writer
  thread's sleep remains (0.6 s, and 5.0 s in the third test).
- **Not clock waits, though they call sleep.** tests/integration/land-stopped-by-signal.py:59, :79 and
  zone/tests/integration/land-v52-sets.py:58 sleep 5 s after signalling their own process, and the signal ends the
  sleep. The 2 tests ran in 0.026 s (queue log 4eecdb.log:166-170) and land-v52-sets in 0.004 s (a8a9f9.log:114).
- **Already validation-only in this run.** The fake-runner and wait helpers in zone/tests/buildq-sched.sh (:1164,
  :1226), slot-queue.sh (:80-88, :136), slot-record.sh (:66-74, :90), zone-job.sh (:134-142, :223, :230, :289-293),
  zone-job-mk.sh and warm-lock-record.sh (:65-71, :193, :204-205) serve checks that the log shows skipped (R-29). This
  report did not trace whether any of the few checks that did run start the fake runner.
- **Bounds, not waits.** A `timeout=` on a subprocess costs time only when something hangs. Examples:
  harness-guard.py:37, zone-guard-stop-compact.py:82, test_own_e2e.py:116, :120,
  test_land_v55_g7_tool_check.py:51, :60, test_land_v55_tm_check_run.py:42 and test_zone_check_linter.py:42, :52,
  :76. These are not candidates.

Together the listed sleeps and limits add up to about 15 s on a pass (the polls return as soon as their event
happens; not measured), so moving them is a rule 11 grouping fix, not a fix for this run's time.

## 5. Options
| Option | What it saves | Owner | Rule change |
|---|---|---|---|
| A. A landing's parallel test steps start together: the queue admits a Stage 2's test steps as one group, or holds the first until all fit | Here about 245 s counted (970.7 to about 725, estimate) | production codeteam (bin/codeteam-buildq, codeteam-land), via Orc-Codeteam-jj | no (queue scheduling) |
| B. Keep each Stage 2 step's .log with its .json in land/stage2-records. land/itest's logs for the two big steps are 0 bytes now (modified 22:06), and the queue's copy lasts 6 h | none directly; makes the next report answerable | production codeteam-land | no |
| C. Run Stage 2's pytest calls with `--durations` so a record names its slowest tests | none directly; sections 2 and 3 could rank tests | production codeteam-land (integration step), zone (bin/zone-tool for the zone step) | no |
| D. Move the 8 files with clock waits in section 4 to validation | about 15 s | zone (zone/tests/integration), Nagatha (tests/integration) | no |
| E. slow-13's option B (a shared seed for test_land_v55_batch.py) and the like for the 14 new zone files | part of zone's growth, not measured | zone | no |

**Recommendation: A first.** It alone brings this run under 900 s. B and C next, so the growth in sections 2 and 3
can be measured instead of estimated. D rides with the next work in those folders. E only after C shows where the
time is.

## Conclusion
- The 970.7 s is D554's union, and it is over 900 s because the build queue held the zone step 335 s behind another
  team's land job, so the two steps ran mostly one after the other. **New cause.**
- The whole tests/integration run comes from the batch partner's landing-tool change (9f033295's accepted reach). D562
  is not the cause. **Not new.**
- Both whole-group steps keep growing (zone 482 to 637 s, tests/integration 472 to 718 s since slow-13) as test files
  are added. The zone half is the cause slow-13 found (fd9ff949), and the tests/integration half is **new** against
  slow-13's 309-513 s band. Neither step alone is over 900 s.
- 8 files wait on a clock (section 4). Together they cost seconds, not minutes.
