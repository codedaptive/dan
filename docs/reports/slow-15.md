# slow#15: agent-a623183135ddba879's Stage 2 counted 16.7 min of tests (Coord-zone, 2026-11-19)

Request lead for Coord-zone, work order wo-zone-slow-15 (codeteam #6305). Follow-up slow#15, opened for zone at
2026-11-19T21:48:14 on work order agent-a623183135ddba879 (vitest-files-skipped-no-tests), Stage 2 at 3a86d4337f
(land/slow-tests.json, `id` "slow#15"). R-26's limit is 900 s; the run counted 1004.5 s (`total_s`). This report
changes no test, no code and no rule, and no test was run for it. Every figure below is read from the records named
beside it. The production build queue keeps its job files and logs for 6 h (~/devlop/codeteam/run/queue.toml
`retention_hours`), so the production queue logs cited here are gone after about 03:50 on 2026-11-20. The fork's
queue (design/codeteam-jj/run/queue) still held jobs from 12:39 when this was read.

## Short answer
D554's union counting and D562 were both in force, and the run still counted 1004.5 s, because:
1. **New: the zone step alone ran 926 s, over 900 s by itself.** No scheduling could have brought this run under the
   limit. It ran the same ZITs as the zone steps an hour earlier (384 tests selected against 381-387), with the same
   CPU (254.7 CPU-s against 251.6), but its pytest block took 630.17 s against 375-396 s. The extra time is waiting,
   not work. What changed is what ran beside it: two of codeteam-jj's own lead whole-zone unit runs and two runs of
   test_land_v55_batch.py were running in the fork's build queue, and none were in the three earlier windows (section 3).
2. **Known (fd9ff949), continuing: the zone ZIT group keeps growing.** 384 pytest ZITs now against 314 at slow-14
   and 233 at slow-13.
3. **Minor: the build queue started the zone step 83 s after its submit** (slow-14's cause, 335 s there). It added
   78.5 s to the union: the integration step's first 69.5 s outside the zone interval, plus the cli step's 9 s.
   Without it the zone step would start at its submit and hold the other two intervals, so the
   run would still count about 926 s (estimate).
The integration step (613 s) ran 71 of the folder's 74 files. That is 9f033295's accepted reach, with D562 dropping
the three unnamed files. It is not the cause, and alone it is under the limit.

## 1. Where the 1004.5 s went
3a86d4337f is Stage 2's merge of integration (c1403da0) and the work order's tip b603f2c6 (`git log -1 3a86d4337f`).
The tip is built on landing's f09e8aba, so the tree tested holds the 16 landings from integration up to f09e8aba
as well as the work order's own four files (`git log --first-parent c1403da0..b603f2c6`; `files` in
land/wo/agent-a623183135ddba879.landed.json). The step rows are landed.log:771 (`stage2`).

| Step | ran s | queued s | Queue job (production queue) | Record | CPU s | Load at start (18 CPUs) |
|---|---|---|---|---|---|---|
| tests zone (zone) | 926 | 83 | 20261119-213125-840fed | 99c8ee99242d | 254.7 | 146.3 |
| integration tests (tests/integration) | 613 | 13 | 20261119-213125-82b1de | 0b066bb47294 | 168.2 | 156.8 |
| rits cli (its lane's test) | 9 | 4 | 20261119-213125-eb4658 | a61823a76bb2 | 2.5 | 158.8 |

Records: land/stage2-records/agent-a623183135ddba879/*.json. The step logs the records name
(land/itest/.test-record-99c8ee99242d.log and .test-record-0b066bb47294.log) were 0 bytes by 21:49, when the next
Stage 2 (queue jobs 20261119-214858-*) reused land/itest. This is slow-14's option B, still open. Only the
queue's copies, cited below, remain. The load figures are context only (rule 11).

### How 1004.5 s is counted (D554 in force)
`run_union` takes each step as [end - ran, end] and sums the union. All three rows have `start` 21:31:24.8
(1795145484.8):
- cli: 21:31:29.6 to 21:31:38.6, 9 s.
- tests/integration: 21:31:38.9 to 21:41:51.9.
- zone: 21:32:48.4 to 21:48:14.4.
The integration interval lies inside the zone interval except for its first 69.5 s, so the two give 995.5 s. Add
cli's 9 s and the total is 1004.5 s, the follow-up's `total_s`. A plain sum would be 1548 s. With every step started
together, the cli and integration intervals would lie inside the zone step's 926 s, so the union would be about 926 s
(estimate). That is still over 900.

### The 83 s queue wait (slow-14's cause, small here)
The production queue's job file for 840fed shows `submitted` 21:31:25.7 and `started` 21:32:48.2. The cli and
integration jobs started 4 s and 13 s after their submits under the team guarantee (`guarantee` "team" in their
job files); the zone job has no `guarantee`, because the team then had a job running. The production queue ran at an
average cost of 7.05 of its budget of 8 during the zone step (job files, `started`, `finished`, `cost`). This is the
queue scheduling slow-14 found (option A there). Here it cost 78.5 s of the count (69.5 s integration prefix plus cli's 9 s), not the overrun.

## 2. The integration step: 613 s, 71 of 74 files
- Its key (record 0b066bb47294, `key`) carries `only=` with 71 files: 22 test_*.py run in one pytest call and 49
  scripts. The folder holds 74 files at 3a86d4337f (`git ls-tree`). The three left out are
  test_codeteam_unlanded_commits.py, test_quiet_seed.py and test_shell_loop_guard_script.py. That is D562
  (production share/codeteam_reaching_tests.py) keeping unnamed test files from widening the run.
- **Why nearly the whole folder: not new.** The work order changed share/lane_ran_no_tests.py, which bin/zone-tool
  imports (bin/zone-tool:50), and the landing scripts drive zone-tool. Designer fact 9f033295 rules that running a landing-tool change against
  nearly the whole folder is rule 11's RIT reach. This report did not re-run the selector.
- **What took the time.** pytest ran 106 tests in 248.85 s (queue log 82b1de.log:3). The 49 scripts took the remaining
  roughly 361 s. They print no time of their own, so no record ranks them. Not measured.
- **The same selection ran faster an hour earlier.** Job 20261119-204058-a8c00a (20:42, the same 71-file `only=`
  list) took 394 s, with pytest at 163.10 s for 106 tests. The whole-folder runs at 20:30 (9392fd) and 20:53 (1b7378)
  took 465 s and 474 s. The 613 s here was stretched in the same window as the zone step (section 3). It is under 900
  s and inside the zone interval, so it does not decide the count.

## 3. The zone step: 926 s, zone's ZIT group
### What it ran (CODETEAM_KINDS_BY_NAME=1)
- **Not the units.** With the switch on, Stage 2 runs no unit tests: it takes the lead's clean unit record at the
  work order's tip (bin/codeteam-land:1971-1972, :1985-1988, :2180-2183; D495). The lead's unit run was fork queue job
  20261119-211630-9494d4: 496 unit tests in 7.35 s within a 631 s run.
- **The whole zone folder's ZITs.** The step's command is `make test-one DIR=zone` under the key
  `one zone owns= group=integration test-group=integration env:CODETEAM_KINDS_BY_NAME=1` (record 99c8ee99242d). A
  zone root the landed files reach gets one zone-test-one (bin/codeteam-land:2640-2658, `zone_tests`). The work order
  changed zone/tests/integration/test_land_v55_zit_vitest.py and zone/docs/INTERFACE.md, and zone/ is the root.
  In it:
  - zone-tool skipped the 27 unit-group scripts in zone/tests (840fed.log:1).
  - pytest ran over all of zone/ with `--codeteam-kind=integration`. The kinds plugin keeps tests under an
    `integration` folder, plus unnamed tests that a unit run would not run (share/codeteam_kinds_pytest.py:4-7,
    `_select` :63-77). That came to 384 selected and 551 deselected (840fed.log:4).
  - Then 41 Python scripts in zone/tests/integration and 13 shell suites ran. The suites skip their clock-heavy
    checks in this group (R-29 lines, :263-480). In all: `test-one: 55 passed` (:488).
- So the 15.4 min was zone's ZITs, whole, because a zone root was reached. No ZUT ran in it.

### What took the time
- pytest: 384 passed in 630.17 s (840fed.log:11), 68% of the step.
- The timed scripts add up to 192.6 s. The slowest: land-v55-seat.py 39.94 s (:228), land-v55-keep-sync.py 30.27 s
  (:193), land-v55-prepare.py 26.54 s (:201), land-v55-folders.py 22.58 s (:169), land-v55-jj-withdraw-real.py
  19.11 s (:185), land-v55-guard.py 12.99 s (:177).
- The untimed rest (8 scripts that print no time, the shell suites, start-up) is about 103 s.

### Why it was 926 s: the same ZITs waited longer (new)
Zone steps in land/itest an hour earlier (production queue jobs and their logs):

| Started | Job | Step s | pytest selected | pytest s | CPU s |
|---|---|---|---|---|---|
| 20:30:41 | 20261119-203034-123d95 (landed.log:765-766) | 586 | 383 | 396.08 | 251.6 |
| 20:42:15 | 20261119-204058-e88df4 | 568 | 381 | 375.10 | (record overwritten) |
| 20:53:58 | 20261119-205211-1716e5 | 687 | 387 | 394.71 | (record overwritten) |
| 21:32:48 | 20261119-213125-840fed (this run) | 926 | 384 | 630.17 | 254.7 |

- **The tests did not change materially.** The tree differs from 20:30's (landed as f09e8aba and fab5429840) in 9
  files (`git diff --stat fab5429840 3a86d4337f`). The only test added to the zone's integration group is one parametrized case in test_land_v55_zit_vitest.py; the unit file tests/unit/test_lane_ran_no_tests.py gained three test functions, which the zone step does not run. Its 5 cases took 32.53 s in the lead's run (fork queue job 20261119-211152-7d2a39).
- **The work did not change.** CPU 251.6 s against 254.7 s. The wall time rose 58% (586 to 926 s), and the pytest
  block 59% (396.08 to 630.17 s). The ZITs start real git, jj, Python and shell processes, and each step mostly waits
  on them (254.7 CPU-s in 923 s). They waited longer here.
- **What ran beside it.** The production queue's occupancy was the same in all four windows: an average cost of 6.9,
  7.19, 7.2 and 7.05 of its budget of 8 (job files). The fork's queue (budget 3, on top of production's 8,
  design/codeteam-jj/run/queue.toml:1-2) was empty in the three earlier windows and averaged 1.93 jobs in this one.
  Those jobs were codeteam-jj's own leads (fork queue job files):
  - 20261119-212542-be293e, agent-a73bfccc97f48950d: a whole-zone unit run, 21:25:46-21:36:10, CPU 155.4 s;
  - 20261119-212836-e9f943, agent-a59c52c05a7739eca: a whole-zone unit run, 21:28:38-21:38:00, CPU 155.8 s;
  - 20261119-213346-aef860, agent-ac0bad04b19d4ef60: test_land_v55_batch.py, 21:33:48-21:39:37, 7 passed in 346.93 s;
  - 20261119-214104-268517, the same lead: test_land_v55_batch.py again, 21:41:04-21:46:34, 7 passed in 325.72 s.
  These are the "four leads" of the order's evidence note. Two more whole-zone unit runs (3b8d1c, 21:14:33-21:24:19,
  and 9494d4, agent-a623183135ddba879's own, 21:16:32-21:27:03) ended before Stage 2 started.
- This is a correlation from the records, not a measurement: no record names which tests stretched, since pytest
  ran without `--durations` (slow-14's option C, still open). The 59% is spread across the pytest block.
  The timed scripts moved less (131 s to 193 s), and land-v55-seat.py not at all (36.42 to 39.94 s).

### Growth: the slow-13 cause, continuing (fd9ff949, not D554 or D562)
The zone ZIT group selected 233 tests at slow-13, 314 at slow-14 (017c4025) and 384 here. Added to
zone/tests/integration since 017c4025 (`git diff --diff-filter=A`): land-v55-approval-keep-composed.py,
land-v55-keep-moved-approval.py, land-v55-keep-sync.py, land-v55-prepare.py, test_land_v55_fix_folder_real.py,
test_land_v55_g7_rit_env.py, test_land_v55_kong_fix_real.py, test_land_v55_zit_passes_vitest.py,
test_land_v55_zit_vitest.py, test_orc_package_refusal.py, test_orc_pathspec.py, zone-tool-kinds.py and
zone-tool-rit-selector.py (13). The quiet runs at 20:30-20:53 already took 568-687 s.

### The two tests the order names: real processes, not clocks
- **zone/tests/integration/land-v55-keep-sync.py** (5 tests): 30.27 s here (840fed.log:193). Earlier runs took
  21.53-48.79 s (fork queue jobs 184418-693d76, 185554-f10115, 211540-2d8991 and 211942-4b3134), and one record shows
  6.9 CPU-s in 44 s (agent-a73bfccc97f48950d, .test-record-bbc3c47635d3.json). The file has no sleep, poll or deadline
  (`git grep` at 3a86d4337f). It waits on real git and jj processes.
- **zone/tests/integration/test_land_v55_batch.py** (7 tests): ten fork queue runs of the file on 11-19 (eight
  at 12:39-16:06 and the two above; 5 or 7 tests) took 152.57-475.53 s, with no code change between some of them. One record shows 55.1 CPU-s in
  327 s (agent-ac0bad04b19d4ef60, .test-record-e49b16f41abd.json). Its function-scoped `batch` fixture (:37-95)
  builds, for each test, a bare remote and a git repo, pushes, makes a jj repo, and adds, records, squashes and
  approves three zone folders. All of these are real processes. The file and the bin/land_v55 code it drives have no
  sleep (`git grep`). bin/codeteam-land's sleeps sit only in the recheck, queue and validate service loops (:5012,
  :5082, :5095, :5867), in the remote check's hang watcher (:5207) and in `wait_loop_exit` (:6278). It is the one file known to take minutes, so it is the
  likeliest single share of the 630 s, but this run gives it no time of its own. Not measured. One lead run at 19:48
  had `--durations=0` (fork queue job 20261119-194843-529d04, 7 passed in 209.87 s): the fixture's setup took
  5.26-14.54 s per test (72.9 s in all) and the test calls 4.84-30.52 s (136.3 s).
Neither is a clock wait. Rule 11 makes a test that starts real processes a ZIT, so neither is a validation candidate
on that ground. Designer fact bd4d489c adds that a move needs a test scout's reading per file.

## 4. Tests that wait on a clock
Read at 3a86d4337f. Each one ran in this Stage 2.

| Test | Lines | What it waits on | Kind (deciding line) |
|---|---|---|---|
| tests/integration/zone-guard-stop-compact.py | :62 (called with 0.6 at :97 and 5.0 at :102) | a thread sleeps 0.6 s (5.0 s in the third test) before writing the late reply, and the test joins it (:87) | outcome check (:93, :98, :103: compact-now was called, `compact_sent` set) |
| tests/integration/land-term-steps.py | :36-37 | a real `sleep 20` step (stopped by the interrupt) and a step polling up to 600 x 0.05 s for its pid file | outcome check (:48, :54-55: the slow step was stopped, not left to finish) |
| tests/integration/land-term-steps.py | :50-53 | polls up to 100 x 0.1 s for the stopped step to be reaped | outcome check (:54: the pid is gone) |
| tests/integration/test_hang_e2e.py | :93, :102 | a silent `sleep 300 & wait` child is stopped only after the 2 s hang window (:29), and a child prints for 10 x 0.5 s (:102) | outcome check (:94, :97, :104-108: exit 124 and HUNG recorded; exit 0 and PASS recorded) |
| tests/integration/test_own_e2e.py | :126 | a stub that runs `sleep 20` (:46) is ended by `/usr/bin/timeout 1` after 1 s | outcome check (:127: exit 124) |
| tests/integration/test_codeteam_fifo_lock.py | :75-79, :82-86, :129; :70-71 | `wait_for` polls every 0.05 s up to 30 s (10 s at :129) for each waiter's ticket; the waiter children poll every 0.05 s for their go file. New since slow-14 | outcome check (:132-133, :149-151: arrival order, tickets removed) |
| zone/tests/integration/disk-and-gate.py | :87 | sleeps 1 s before checking the background trash emptying | outcome check (:88: the trash is empty) |
| zone/tests/integration/queue-sweeper.py | :27 | sleeps 0.5 s after the sweep before checking which real `sleep 60` processes (:16, :23) were stopped | outcome check (:28-33: which jobs and processes were stopped or left) |
| zone/tests/integration/test_land_v55_slow_publish.py | :66-72 | polls up to 30 s at 0.05 s for a notification line | outcome check (:73-74: the notices that were sent) |
| zone/tests/integration/test_land_v55_slow_zit.py | :48-54 | `_notifications` polls up to 30 s at 0.05 s | outcome check (:64-67, :80: the flag, the record and the notices) |

- **Not clock waits, though they call sleep.** tests/integration/land-stopped-by-signal.py:59, :79 and
  zone/tests/integration/land-v52-sets.py:58 sleep 5 s after signalling their own process, and the signal ends the
  sleep. The 2 tests ran in 0.003 s (82b1de.log:234) and land-v52-sets in 0.007 s (840fed.log:115).
- **Fakes, not waits.** land-v52-service.py:51 (a fake `sleep`), test_tmux_add_terminal.py:53-63 (counted polls),
  test_codeteam_jj_folder_sparse_fs.py:92, :108 and test_land_v55_folder_seed.py:130, :137 (a mocked timeout).
- **Already validation-only in this run.** The shell suites' clock checks (buildq-e2e.sh, buildq-sched.sh,
  slot-queue.sh, slot-record.sh, zone-job.sh, zone-job-mk.sh, zone-test-one.sh and the rest) print `skip ...
  validation group only (R-29)` (840fed.log:263-480).
- **Bounds, not waits.** A `timeout=` on a subprocess costs time only when something hangs. Examples:
  harness-guard.py:46, zone-guard-stop-compact.py:82, test_own_e2e.py:116, :120,
  test_cli_and_land_link_team_skills_match_expected.py:40, :88, land-check-bytecode.py:92,
  land-team-skills-tracked.py:34, :54, test_land_v55_g7_tool_check.py:51, :60, test_land_v55_tm_check_run.py:42 and
  test_zone_check_linter.py:42, :52, :76. These are not clock waits.

Together the listed sleeps and limits come to about 15 s on a pass (the polls return as soon as their event happens;
not measured). No test compares a time or rate with a target, so none is a validation test (rule 11), and no test
moves: each asserts what the code produced.

## 5. Options
| Option | What it saves | Owner | Rule change |
|---|---|---|---|
| A. Run the zone step's pytest with `--durations` (or keep per-test times in the record), so the next report can rank the 384 ZITs instead of correlating windows (slow-14's C) | none directly; makes B and C measurable | zone (bin/zone-tool, the zone step's runner) | no |
| B. Keep a Stage 2 land job from sharing the machine with the same team's lead whole-zone runs: hold the fork queue's dev runs while that team's Stage 2 test steps run, or give Stage 2 a share both queues respect | here about 240-340 s of the zone step (926 to the 568-687 s of the quiet hour, estimate) | production codeteam (bin/codeteam-buildq and the two queues' budgets), via Orc-Codeteam-jj | no (queue scheduling) |
| C. A shared seed for test_land_v55_batch.py's fixture (slow-13's option B), and the same for the other per-test real-repo fixtures in zone/tests/integration | part of the pytest block; per file 152-476 s today, its share of this run not measured | zone | no |
| D. Keep each Stage 2 step's .log with its .json in land/stage2-records (slow-14's B): land/itest's two logs were 0 bytes 1 min after landing | none directly; the queue's copy lasts 6 h | production codeteam-land | no |
| E. Leave the 10 clock-wait tests in section 4 where they are | none | none | no; each is an outcome check, so it stays an integration test (designer fact bd4d489c declined the move) |

**Recommendation: A and B first.** A is zone's own and cheap. B is the only option that addresses this run's cause.
C after A shows the batch file's share. D rides with the next codeteam-land change.

## Conclusion
- The 1004.5 s is D554's union. The zone step alone ran 926 s, so this Stage 2 was over 900 s however its steps were
  scheduled. **New cause:** the same ZITs, with the same CPU, ran 58% longer than an hour earlier. The only
  difference the records show is codeteam-jj's own lead runs in the fork's queue beside it (two whole-zone unit runs
  and two test_land_v55_batch.py runs). The ZITs wait on real processes, not on a clock.
- The integration step's near-whole-folder run is 9f033295's accepted reach, with D562 dropping three unnamed files.
  The 83 s queue wait is slow-14's cause, worth 78.5 s of the count here (69.5 s integration prefix plus cli's 9 s). **Not new.**
- The zone ZIT group keeps growing (233, 314 and now 384 tests at slow-13, slow-14 and here). That is fd9ff949's cause,
  continuing.
- 9 files wait on a clock (section 4). Together they cost seconds, and each checks an outcome, so none moves to
  validation. land-v55-keep-sync.py and test_land_v55_batch.py wait on real git and jj processes, not on a clock, and
  are ZITs by rule 11.
