# slow#18: why runtime's lane step ran 7.8-11.2 min of Stage 2 on 2026-11-24 (runtime, 2026-11-26)

Request lead for the runtime lane, work order slow-18-runtime-report (general.log:11567-11568, 11668, 11696). Follow-up
slow#18 (land/slow-tests.json, `id` "slow#18") was opened at 15:31:30 for zone runtime on work order
agent-a2dce56bb2a594d6a, Stage 2 at aea9988564. The same flag came back twice that day under the same follow-up. R-26's
limit is 900 s.

| Flag (general.log) | Batch commit | runtime step: start, s, CPU s, load | tests/integration step: start, s, CPU s, load | R-26 count |
|---|---|---|---|---|
| 15:31 (:11567) | aea9988564 | 15:16:03, **465**, 263.1, 95.6 | 15:23:50, 459, 216.1, 120.0 | 927 s (15.4 min) |
| 17:45 (:11668) | 98059006da | 17:37:08, **498**, 280.3, 73.2 | 17:29:59, 427, 212.3, 94.5 | 925 s (15.4 min) |
| 19:07 (:11696) | 1866979d5b | 18:46:38, **669**, 346.6, 101.6 | 18:57:48, 557, 225.2, 91.1 | 1226 s (20.5 min) |

No test was run for this report, and no code or test was changed. Sources: land/slow-tests.json (slow#18, and slow#19
for the same pattern in zone orc); the zone-tool records kept per batch in land/stage2-records/batch-<commit>/ (`time`
is the run's start, `seconds` its run); the build queue's history design/codeteam-jj/run/queue-history.jsonl and its
retired job files in run/queue-cleared-20261123/; the Stage 5 log land/recheck-logs/5b98b36870-tests-runtime-its-lane-s-test.log
(11-24 19:53); and, for per-file seconds, the newest runtime lane record with `--durations`,
jj-integration/.test-record-4e7d5c66adeb.{json,log} (main 960bf35b, 11-26 22:59, load 8.6). Code read with
`git show <commit>:<file>` in design/codeteam-jj. Times are local (-06:00).

## Short answer
Two causes, and neither is the tests getting slow in one go.
1. **The two Stage 2 steps took turns.** In all three batches the second step started 1-2 s after the first ended, and
   slow-tests.json gives the second a `queued_s` equal to the first's run (468 s at aea9988564). R-26 counts the union
   of the steps' run times, so taking turns makes the count the sum: about 465 + 460 s, where the two side by side
   would count about 465 s. That alone takes each of the three flags over the limit. By the code at those commits
   the runner should have run them side by side (section 2). The records can't say why it didn't. Buildq has since
   checked (general.log, 11-26 23:20): every such pair has run side by side since runner pid 80105 started (11-25
   09:05), and a runner older than 95acc231 is not the cause (see section 2).
2. **The runtime step itself is load-stretched and growing.** Its CPU was 263-347 s; its run was 465-669 s at load
   73-102 on 18 CPUs. The same step ran in 218 s (CPU 162) at load 7.9 just after midnight (1a1089fbb1, 11-25 00:05).
   Most of its pytest time is 27 zone guard ZIT files (26 in the durations record; test_zone_guard_own_name.py is
   not among them) (1439 cases, each a fresh git repo plus a real hook subprocess)
   and one file that runs the real tests/run.sh three times (section 3).

The codegraph-first cases are not part of it: about 1 s per run (section 4).

## 1. What ran
The landing step `tests runtime (its lane's test)` is runtime's lane command under key
`lane runtime test-group=integration` (record `command`):
`zone-tool test-one tests/runtime && if [ "$CODETEAM_TEST_GROUP" != unit ]; then bash tests/run.sh; fi`.
At aea9988564 that is:
- one pytest over tests/runtime with the kinds plugin, integration group: **1387 selected, 523 deselected** (the 11-24
  19:53 Stage 5 log :5, same tree). On 11-23 at a596728d1d (slow-16) the same step ran 597;
- tests/runtime/tests/integration/question-tool.py;
- then tests/run.sh: 315 checks over 11 sections ("== 315 passed, 0 failed", record `counts`).

The pytest leg is most of it. The 19:53 Stage 5 run (5b98b36870, load about 100) had pytest alone at **397.4 s**
(log :85; it failed one test, so run.sh did not run). At low load the split is pytest 128.5 s and run.sh about 80 s
(land/itest record at 3a4248ca, 11-25 00:45, load 11.0, 210 s).

## 2. Why the steps took turns
The landing tool starts both steps at once (`step_results`, concurrent by default; queue_batch's `_run_steps` passes no
`concurrent=False` for test steps), and each submits a build queue job in land/itest. So the wait was in the queue.

On 11-22 to 11-23 04:04 the runner started the pair within seconds of each other (retired job files, `started`).
From the 11-23 14:42 batch (9b8073f64a) to the last pair at 11-25 00:08, every pair in stage2-records ran in strict
turns, whatever the load. The 00:05 batch at load 7.9 still started its second step at 00:08:41, 1 s after the
first ended. In the queue history for 15:16-15:31 on 11-24, the runtime job and then the integration job were the only
`land` jobs running.

By the code at aea9988564 they should not have waited:
- `job_port` (share/codeteam_job_port.py) gives `lane ...` keys the port "lane tests" and `repo tests/integration ...`
  the port "tests/integration" (land/itest has no Cargo.toml or Package.swift), so `tree_busy` does not hold one for
  the other. That is slow-16 option 2, 921c6594, which reached main at 95acc231 (11-23 13:01).
- `pool_admits`: land's guaranteed share is 2 and only one land job ran, so the pool admits the second.
- The swap guard holds only `dev`; `--single`'s lock is per key; the warm lock is held only while a tree warms.

Before 95acc231, `job_port` gave every key not starting `one ` the port `*`, and the runner has taken its port from
share since 1d1b1bf5 (11-22). A runner process started between those two commits would make both steps take turns.
That fits the switch from side by side to turns after the runner restarted following its 11-23 08:00 stop (slow-16 §5).
It also fits the turns lasting until the runner seen today (pid 80105, started 11-25 09:05). If that is the cause,
the restart-on-promote (22bc9c12, codeteam-buildq names codeteam_job_port) did not happen for 95acc231. This is an
inference: the job files for 11-24 were retired after 6 h (queue.toml `retention_hours`), and buildq.log is empty.
Buildq's check does not support it: general.log 10057 shows a restart for 95acc2312a at 11-23 14:34, the turns began
at 14:42, and they went on through eight more restarts to 11-24 14:52. Which runner served land/itest then is not
recorded; buildq's option 2 order records it from now on. Buildq also found that a v5.5 publish restarts no build-queue
runner, and that the restart step names a launchd label that is not loaded; land has that order.

slow#19 (zone orc, 11-24 19:53, steps 515 and 410 s, second queued 516 s) is the same pattern.

## 3. The runtime step by file
The 11-24 records give no per-test times. Of the records I found that do, the newest is the main run at 960bf35b
(11-26, load 8.6, 327 s, CPU 313). Its pytest is split by folder:

| Leg | s |
|---|---|
| pytest tests/runtime/integration: 1631 passed | 221.7 |
| pytest tests/runtime/tests/integration: 25 passed | 8.07 |
| pytest tests/runtime (rest): 9 passed | 1.91 |
| question-tool.py | 1.3 |
| codegraph-first.sh | 1.2 |
| tests/run.sh, 315 checks | about 92 (the rest) |

Pytest by file (setup and call, from `--durations=0`):

| File | Cases | s | What costs |
|---|---|---|---|
| 26 test_zone_guard_* files together | 1439 | **145.8** | each case: a new tmp repo with `git init` and `git add`, built by each file's own fixtures (not tests/runtime/conftest.py's `guard` fixture), then `zone-guard.py pretool` as a real subprocess |
| test_zone_guard_ref_wrappers.py | 216 | 21.7 | as above |
| test_zone_guard_ref_moves.py | 178 | 21.4 | as above |
| test_zone_guard_generated_writes.py | 29 | 17.2 | as above, plus 7.6 s setup |
| test_zone_guard_harness_archive.py | 143 | 12.2 | as above |
| test_zone_guard_scratch_clone.py | 37 | 10.3 | as above |
| test_run_sh_real_selector.py | 11 | **55.3** | runs the real tests/run.sh: the `shared_run` setup 35.2 s, `test_real_run_sh_concurrent_selectors_both_succeed` 19.8 s |
| test_preflight_lookup_pool.py | 5 | 6.3 | one case 4.2 s |
| every other file | 215 | about 25 | |

- **The zone guard ZITs (65% of pytest).** They are right to be integration tests: they run the real hook. The cost is
  per case: about 0.1 s idle, three times that at load 90. At aea9988564 there were 19 such files. The diff
  aea9988564..1866979d5b adds ref_wrappers (+186 lines), ref_remotes (+121) and more, and the CPU of the step rises
  from 263 to 347 s over those three batches. From 11-25 to 11-26 the integration group grew from 1409 to 1665 cases
  and its idle run from 210 s to 327 s.
- **test_run_sh_real_selector.py (25%).** It has been in the group since 11-16 (0d117085). In it the real run.sh
  runs three times: once to its sixth selected case and twice side by side. With run.sh's own run after pytest, that
  is run.sh about one and a half times per Stage 2.
- **Load.** Wall time was 1.8-2.0 times CPU at load 73-102, and 1.0-1.35 at load 8-9. CPU time also rose with load
  (162 s idle against 263 s loaded for nearly the same tree), which fits sharing cores with other teams' jobs.

What slow-16 already found and what is new:
- slow-16's cause was the runner being down (fallback) and fallback counting the wait. Both are fixed: the
  fallback's "queued N s, ran M s" line was promoted in f9e6d779 (11-23), and on 11-24 the runner was up (zone-tool
  printed "queued 516 s, ran 410 s (job ...)", recheck log :110). Its options 1 and 2 are in the code.
- New: the steps still took turns with the runner up (section 2), and the runtime step's own run grew. At 11-23 the
  step's run was 431-489 s with 597 tests. On 11-24 it was 465-669 s with 1387. The source loads of bin/codeteam that
  slow-16 §7 counted (about 8-25 s) are still there and still small.

## 4. The codegraph-first cases (order codegraph-first-group-move)
They are not part of this time.
- At aea9988564, tests/run.sh:1297 ran tests/runtime/tests/codegraph-first.sh with no group gate (the gate came
  with the hooks squash 19da7f99, 11-25), so its cases ran inside run.sh in the Stage 2 step. That is one `check`
  line among 315 ("PASS a code-symbol rg/grep asks CodeGraph first", record tail).
- At main the file runs as its own zone-tool leg in the integration run in 1.2 s (27 `expect` cases plus the inline
  ones), and run.sh's `cf_cases` (:1300-1304) runs it once more. That is about 2.5 s of a 327 s run.
- A unit record: the lane command skips run.sh when CODETEAM_TEST_GROUP is `unit`, and the leg skips itself there.
  No unit lane record (key `lane runtime`) is on disk now, so the records can't say whether a unit lane run sets
  that variable. If it is unset, `"" != unit` holds and run.sh runs, cf_cases included. That is the group-move
  order's question; at about 1 s it does not change the time either way.

## Options, each with its effect
| # | Option | Owner | Effect |
|---|---|---|---|
| 1 | Find why the runner ran land/itest's lane and repo steps in turns on 11-23 14:42 to 11-25 00:08. Check that the 11-25 09:05 runner runs them side by side, and that a promote changing share/codeteam_job_port.py restarts it | buildq | Each of the three batches counts about its longer step: 465, 498 and 669 s. All under 900 s. |
| 2 | Keep the job files of land steps (or log the runner's start decision, with its reason, when a queued job waits) longer than 6 h | buildq | Lets the next report read the cause from a record. |
| 3 | Zone guard ZITs: build the fixture repo once per module where the cases only read it (most are one `pretool` call on a fixed tree) | hooks (it owns all 27 files, teams/codeteam-jj.toml:424, :427) | Removes the `git init`/`git add` from about 1400 cases. A guess, not measured: several tens of seconds idle, about twice that loaded. The hook subprocess stays; it is what makes them ZITs. |
| 4 | Move cases that only judge a command string (wrapper lists, words) to in-process calls in the unit group, case by case, where they need no real git or file | hooks (the guard's ZUTs) | Takes them out of the integration step. Rule 11 decides per case. Not a blanket move. |
| 5 | test_run_sh_real_selector.py: one real run.sh run for the shared and the concurrent cases, or move it to validation if it proves the shell suite, not runtime's interface | runtime | About 20-55 s idle, more under load. |
| 6 | Nothing for the codegraph-first cases on time grounds | - | About 1-2.5 s. |
| 7 | Rule change | none | Not indicated. R-26 measured correctly. The count was high because two steps that should overlap did not, and because the step runs on a loaded machine. |

## What this asks for
No rule change. A NOTE for buildq (options 1 and 2): the cause the records can't settle is theirs. Options 3 and 5
are runtime work orders if Orc wants them. Option 4 needs hooks.

Since the v5.5 switch, Stage 2 no longer runs this pair: the zone checks are single-step G4 runs (slow#20, slow#21).
So cause 1 may not come back in this form. Cause 2 will. The queue history shows the runtime integration step alone
at 1176 s (land) and up to 1888 s (post) on 11-25, with CPU 466-472 s. At G4 the runtime lane can pass 900 s on its
own when the machine is loaded. Options 3 to 5 are what lower it.

Closes slow#18 when Orc lands it as docs/reports/slow-18.md with `--fixes slow#18`.

## Outcome (Orc, 2026-11-26)
- Options 1 and 2: buildq checked option 1 (section 2) and is doing option 2 itself, as a low-priority order. Land
  makes a publish restart the build queue when it changes buildq code (publish-buildq-restart).
- Option 3: hooks, order zone-guard-repo-once.
- Option 5: closed with nothing to do. test_run_sh_real_selector.py already shares one module-scoped run.sh run across
  8 of its 11 tests; the concurrency test needs its two live runs.
- The run.sh gate in runtime's lane test line (teams/codeteam-jj.toml) now reads the group as zone-tool's test_group()
  does (CODETEAM_TEST_GROUP, else GROUP, else unit, an empty value counting as unset), so a unit run no longer runs
  tests/run.sh (section 4).
