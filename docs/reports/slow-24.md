# slow#24: why runtime's lane test ran 16.3 min at G4 on 2026-11-28 (runtime, 2026-11-28)

Request lead for the runtime lane, work order slow-24-runtime-report (codeteam #20336). Follow-up slow#24
(land/slow-tests.json, `id` "slow#24") was opened at 10:07:08 for zone runtime, `from` zone/runtime, stage G4, commit
878ac56245. One step: `tests runtime (its lane's test)`, `run_s` 979, `queued_s` 298, `build_s` 0, `total_s` 979.
R-35's limit is 900 s.

No test was run for this report, and no code or test was changed. Sources:
- the build queue job design/codeteam-jj/run/queue/20261128-094549-4be899.json and its log (.log beside it, with
  zone-tool's per-leg `ok` lines);
- its zone-tool record zwt/runtime/.test-record-4e7d5c66adeb.{json,log} (`seconds`, `cpu_seconds`, the load fields,
  `file_seconds`, and pytest's `--durations=0` in the log);
- for the same step 45 minutes earlier: job 20261128-090545-c3e6e1 and its record jj-integration/.test-record-4e7d5c66adeb.{json,log};
- every other job file of 11-28 in run/queue (who ran beside it), and run/queue-history.jsonl (the step's history);
- the hooks lane's concurrent record wo/hooks/guard-jin-receipts/.test-record-d887a871842e.json;
- code and tests read with `git -C design/codeteam-jj show 878ac56245:<file>`.

Times are local (-06:00). Load is the record's, on 18 CPUs.

## Short answer
The tests did not get slower. The machine was loaded and the step was stretched by it.
1. **The 1280 s the zit printed is 298 s of queue wait plus 979 s of run.** Submitted 09:45:49, started 09:50:46,
   finished 10:07:07. R-35 counts the 979 s, and slow-tests.json does the same. The wait came from a full queue: 5-11
   jobs were waiting from 09:45 to 09:50.
2. **The 979 s is the same tests taking about twice as long as they did 45 minutes earlier.** At 09:05 the same key
   ran 470 s (CPU 366, load mean 46.5) on main 2e85abe8. Between that tree and 878ac56245 the integration tests differ
   by one changed line. At 09:50 it took 979 s (CPU 407, load mean 90.3). CPU rose 11% and wall time 108%. Every big
   piece stretched by about the same factor, 2.0-2.2x (section 3), so no single test regressed.
3. **Two pieces make up 90% of the run:** the 26 zone guard ZIT files (1439 cases, 396 s), and the real tests/run.sh,
   once as the lane command's own leg (about 311 s) and three more times inside test_run_sh_real_selector.py (179 s).
   slow-18 found both.

On load: **stage5-jin-runtime did not stretch it.** Its six queue jobs that day were 3-9 s each, and only about 14 s of
them overlapped this run. The load came from the rest of the host. land's zone run ran through the whole window,
another land whole-zone run started 09:50, and tessera ran about 5,000 job-seconds of cargo. The hooks lane's lead
guard-jin-receipts also ran the same folder, tests/runtime/integration, for 703 s of this run's 979 s (section 4).

## 1. What ran
The step is runtime's lane command, key `lane runtime test-group=integration`, class `post`, in zwt/runtime (job
`command`):
`zone-tool test-one tests/runtime && if [ <group> != unit ]; then bash tests/run.sh; fi`.

| Piece | s | Source |
|---|---|---|
| queue wait (not counted by R-35) | **297.5** | job `submitted` 09:45:49.3, `started` 09:50:46.8 |
| leg tests/runtime (rest): 9 passed, 520 deselected | 3.7 | job log :8 |
| leg tests/runtime/integration: 1650 passed in 631.22 s | **631.7** | job log :35; record log :5013 |
| leg tests/runtime/tests/integration: 25 passed in 18.40 s | 18.8 | job log :40 |
| leg question-tool.py | 8.9 | job log :62 |
| leg codegraph-first.sh: 29 passed | 5.2 | job log :94 |
| test-one, 5 legs | 668.3 | sum |
| tests/run.sh: 315 passed over 10 sections, codegraph-first's 29 again inside it | **about 311** | record `seconds` 979 less the legs |
| the run (record `seconds`, R-35's count) | **979** | record; slow-tests.json `run_s` |
| zit's printed total | 1280 | wait + run + about 3 s at the ends |

## 2. The run by file
`file_seconds` in the record sums to 660.8 s over the five legs (setup and call per file). The rest of the 979 s is
run.sh.

| File or group | Cases | s here | s at 09:05 (load 46.5) | s idle (11-26, load 8.6, slow-18) | What costs |
|---|---|---|---|---|---|
| 26 test_zone_guard_* files together | 1439 | **395.7** | 196.1 | 145.8 | each case builds a new tmp repo (`git init`, `git add`) and runs `zone-guard.py pretool` as a real subprocess |
| of which test_zone_guard_generated_writes.py | 29 | 78.5 | 20.8 | 17.2 | as above, plus git ancestry set-ups of 1.5-3 s per case |
| of which test_zone_guard_ref_wrappers.py | 216 | 50.4 | 30.4 | 21.7 | as above |
| test_run_sh_real_selector.py | 11 | **178.5** | 79.6 | 55.3 | the real run.sh three times. `shared_run` setup took 106.5 s (51.1 at 09:05, 35.2 idle) and `test_real_run_sh_concurrent_selectors_both_succeed` 69.8 s (28.0, 19.8) |
| test_v55_plan_check_set_member.py and _history.py | | 26.5 | 9.4 (set_member only) | | real git histories, 1.4-4.9 s per case |
| tests/runtime/tests/integration (5 files) | 25 + 2 | 27.2 | 18.3 | 9.4 | test_preflight_lookup_pool.py 13.0 s |
| every other file | about 200 | about 32 | | | |
| tests/run.sh leg | 315 | **about 311** | about 141 | about 92 | the shell suite, whole |

Run.sh runs four times per lane step: three times inside test_run_sh_real_selector.py and once as its own leg. That
is 489 s, half the run. The zone guard ZITs are another 40%.

## 3. Was it load? Yes
The same step on nearly the same tree, three ways (records `seconds`, `cpu_seconds`, `load_mean`):

| Run | Tree | s | CPU s | wall/CPU | load mean |
|---|---|---|---|---|---|
| 11-26 23:45, post (queue history) | main | 259 | 244.0 | 1.06 | (not in history) |
| 11-28 09:05, land, jj-integration | main 2e85abe8 | 470 | 365.9 | 1.28 | 46.5 |
| **11-28 09:50, post, zwt/runtime (slow#24)** | 878ac56245 | **979** | 406.6 | **2.41** | 90.3 |

From 2e85abe8 to 878ac56245 the runtime tests differ by one changed line in test_v55_orc_landing_text.py and one new
unit file (`git diff --stat` on tests/runtime and tests/run.sh). The test counts are the same: 1650, 25 and 9. The
pieces stretched evenly from 09:05 to 09:50:
- 1650 integration cases: 306.2 s to 631.2 s (2.06x);
- zone guard files: 196.1 s to 395.7 s (2.02x);
- real selector file: 79.6 s to 178.5 s (2.24x);
- run.sh leg: about 141 s to about 311 s (2.2x).
generated_writes stretched most (3.8x). Its cases each build git ancestry, and those wait on the disk and on git.

So the flag is load. CPU time rose only 41 s, which fits sharing cores with other jobs, as slow-18 §3 saw. Even
loaded at 46.5 the step was well under 900 s.

## 4. Who loaded the host (09:50:46 to 10:07:07)
From the 11-28 job files: 10-13 queue jobs were running at every minute of the window. Job-seconds that overlapped
this run, by session:

| Session (worktree) | Job-s in window | What |
|---|---|---|
| land (zwt/land), post, started 09:25 | 981 | land's whole zone run (`one .`), still running at 10:52 |
| land (validate-note-once), dev, started 09:50 | 981 | another land whole-zone run, still running at 10:52 |
| tessera, about 10 sessions | about 5,100 | cargo `slot` builds and `one crates/...` tests |
| tessera Nagatha (jj-integration) | 927 | integration |
| **hooks (guard-jin-receipts)** | 782 | `one tests/runtime/integration`, 09:57:39-10:09:25: the same zone guard and real-selector files as this run, 703 s, CPU 267, its real selector file 258 s |
| moot ConvergenceKit | 685 | xcodebuild |
| mortar Nagatha (jj-integration) | 571 | integration |
| zonetool (stage5-jin-zonetool) | 328 | zone and unit tests |
| **runtime (stage5-jin-runtime)** | **9** | six render-test jobs that day, 3-9 s each |

The hooks lane's run and this one ran the zone guard ZITs and three real run.sh drives each, side by side, for
9.5 minutes. That is a heavy, git- and process-bound load twice over. The queue counts each such run as cost 1.

## 5. What slow-16 and slow-18 already found, and what is new
Already found:
- slow-16: the runner was down, and the fallback counted the wait. Fixed. This run went through the runner
  (`fallback` false), and the wait is kept out of the count (`queued_s` 298).
- slow-18 cause 1: two Stage 2 steps took turns. Gone. G4 is one step.
- slow-18 cause 2: the step is load-stretched, mostly by the zone guard ZITs (1439 cases) and the real run.sh. slow-18
  said cause 2 would come back at G4, and this is it.

New:
- **A direct same-day comparison** (section 3): the same tests 470 s at 09:05 and 979 s at 09:50. This settles the
  question as load, not code.
- **The record now has per-file seconds** (`file_seconds`), so this report reads them from the flagged run itself,
  not from another one.
- **The zone guard group did not grow** since slow-18: 26 files, 1439 cases. The step's growth since 11-24 (1387 to
  1684 cases) is elsewhere and small. Idle, the whole step is now 259-327 s, CPU 244-313.
- **The real selector file's share grew**: 178.5 s, 18% of the run. Its `shared_run` setup alone took 106.5 s.
- **The same folder ran twice on the host at once**, from two lanes (section 4).
- **The zit's printed 1280 s includes the queue wait.** R-35's 979 s is right. Someone reading the zit line sees 21 min.
- The queue history shows this key over 900 s 13 times from 11-25 to 11-27 (930 to 2020 s, CPU 340-496). Those job
  files are retired (6 h), so the records can't say which of those runs were G4 runs.

## Options, each with its effect
| # | Option | Owner | Effect |
|---|---|---|---|
| 1 | test_run_sh_real_selector.py: drive run.sh once for the shared and the concurrent cases, or move the file to validation if what it proves is the shell suite rather than runtime's interface (slow-18 option 5, not yet taken) | runtime | 55 s idle, 80 s at load 46, 179 s at load 90. A merged drive saves about the concurrent case (20-70 s). Moving the file saves all of it. |
| 2 | Zone guard ZITs: build the fixture repo once per module where a case only reads it (slow-18 option 3) | **hooks** (the walls give tests/runtime/integration/test_zone_guard_* to hooks; slow-18 put runtime first) | Removes the `git init`/`git add` from about 1400 cases. Not measured. Part of 146 s idle, 396 s here. |
| 3 | A parallel leg for tests/runtime/integration (next-review item 35(a)) | zonetool | 50-70% off on a quiet host, by that item's estimate. At load 90 on 18 CPUs the extra workers compete for the same cores, so the gain is smaller. |
| 4 | The zit's PASS line prints `queued N s, ran M s` as zone-tool does, rather than one total | land (the zit's printer) | The printed number matches R-35's (979, not 1280). No time saved. |
| 5 | Keep two runs of the same heavy ZIT folder from running at once on the host | buildq | About 9.5 min of doubled load gone in this window. Another lane's dev run would wait for a G4 run. This is a scheduling choice: see below. |
| 6 | Nothing in runtime's code for this flag | - | The same tests ran 470 s on the same morning. |

## What this asks for
No code fix is owed for slow#24. Its cause is host load, and this run adds evidence to the question already waiting on
Bob as next-review item 35, "R-35's time limit under machine load"
(design/Designer-CodeteamJJ/ledger/reports/next-review-list-2026-11-27.md:131). Under each of item 35(c)'s options:
- **(i) as now:** flagged, as here.
- **(ii) count CPU time:** 406.6 s, under 900. No flag.
- **(iii) say load, and open no follow-up when CPU is under 15 min:** no follow-up.
- **(iv) hold integration runs until load is under the CPU count:** load stayed 80-90 for the whole window, so the run
  would have waited. Its wall time would then be near the 259-327 s seen idle.
- **(v) Orc-Codeteam-jj's pick, a follow-up only when CPU rose against the zone's last run at that step:** whether
  this one would open depends on which run is "last". CPU rose against the 09:05 run on main (366 to 407 s). It fell
  against the 11-27 runs (456-496 s).
- **(v) Orc-Moot's pick, keep a G7 run apart from heavy jobs:** this run was G4. Option 5 above would be the same
  idea at G4.

Options 1, 3 and 5 need no rule. Options (ii), (iii), (iv) and the keep-apart idea change how R-35 measures or how the
queue schedules, so they are Bob's. Options 1 and 2 lower the step whatever he decides. Option 1 is a runtime work
order if Orc wants it. Option 2 is the hooks lane's.

Closes slow#24 when runtime's next squash lands with `--fixes slow#24`.
