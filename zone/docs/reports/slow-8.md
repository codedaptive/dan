# slow#8: retry-leftover's Stage 5 recheck ran 16.0 min of tests

Request lead for Coord-zone, 2026-11-15. Follow-up slow#8 (codeteam #3314), opened for zone on work order
agent-a3006040490e12e7e (retry-leftover), Stage 5 recheck of M 414a4d66. R-26 (production's number for Bob's 15-minute ruling, as the landing tool cites it;
R-35 in this team's register, S-30) sets the limit at 900 s; the recheck ran
961 s, 61 s over. This report changes no test, no code and no rule. Paths under `land/` are
/Users/bob/devlop/team-codeteam-jj/land/; queue jobs are /Users/bob/devlop/codeteam/run/queue/<ticket>.json; test
records are /Users/bob/devlop/team-codeteam-jj/land/itest/.test-record-<id>.json and .log. The four .log files are empty now, so log lines cited below are those of the same
jobs' queue logs, <ticket>.log. No test was run for it. Line numbers into `land/` files were read at
2026-11-15T16:31 (-06:00). slow-tests.json is rewritten live and the other `land/` files are appended live, so the
id, `M` hash, `time` or `hash` cited beside a line number is the anchor; the line is where it stood then.

## Short answer
Nothing extra rode on this run. The recheck had the same four steps as every other flagged recheck today, and its 961 s is
the lowest of the eight rechecks flagged today (table below). What was new was the order of the steps: zone's own
step (380 s) beat tests/integration (370 s) by 10 s. Because zone's step was now the slowest, a new follow-up opened
for zone. The seven earlier Stage 5 flags today had tests/integration as the slowest step, so each was recorded on
slow#5 and opened nothing.

## 1. Where the 961 s went
R-26 counts each step's own run, waits excluded: `ran`, zone-tool's "ran R s" (D475, 13b6ffd; `step_run_seconds`,
/Users/bob/devlop/codeteam/bin/codeteam-land:1306; limit :1303). The 961 s is the sum of `ran`, not elapsed time
(land/integration-results.jsonl row M=414a4d66, line 139, `slow_tests`; land/slow-tests.json slow#8, `"id": "slow#8"`, line 642).

| Step | ran s | queued s | Record | CPU s | Load at start (18 CPUs) |
|---|---|---|---|---|---|
| tests zone (zone) | 380 | 476 | c297c1922181, 379 s | 141.7 | 94.0 |
| integration tests (tests/integration) | 370 | 91 | 5cdab520777b, 369 s | 104.6 | 126.0 |
| tests cli (its lane's test) | 144 | 460 | 3adb26b84d11, 144 s | 76.1 | 97.2 |
| tests v2 (v2) | 67 | 473 | 7fae79f0df6b, 66 s | 32.9 | 94.0 |
| **sum** | **961** | | | | |

ran and queued come from land/integration-results.jsonl row M=414a4d66 (line 139). Seconds, CPU s and load come from each record's
`seconds`, `cpu_seconds` and `load_at_start`.

- **Elapsed time was 900 s.** The recheck ran from 15:40:09 to 15:55:09 (land/recheck.jsonl row M=414a4d66, line 139, `time` and `done`).
  The four jobs were submitted at 15:40:53. The integration job started after 91 s and ran alone. The other three
  started after it finished (15:48:33) and ran side by side: cli at once (1794779313.6, the integration job's
  finish), v2 at 15:48:46 (1794779326.7) and zone at 15:48:48 (1794779328.8) (queue 20261115-154053-0072cb, -d5154d,
  -deca81, -f610f5). So the 961 s sum is more than the 765 s between the first start and the last finish.
- **The machine was heavily loaded.** Each step used far less CPU than its elapsed time (zone used 142 CPU s in
  379 s). While the integration job ran, a full `repo tests/validation` run of this team (land/validate) overlapped
  it for its whole 370 s, and moot's GeniusLocusKit landing for 323 s. While the zone step ran, it overlapped
  validation's cli run for 359 s, moot's AriaMcpKit landing for 294 s, and Stage 2 of agent-a360ebd338d34b8b1 (its
  tests/unit step for 122 s, cli for 167 s, tests/integration for 163 s, zone for 84 s) and of agent-a0ba7b34bb1428a6b (zone, 88 s).
  It also overlapped this recheck's own cli and v2 steps. (Queue jobs dated 20261115-13* to -15*, compared by
  `started` and `finished`.)
- Stage 2 of the same order ran 1191 s (land/wo/agent-a3006040490e12e7e.landed.json `slow_tests`;
  land/landed.log row hash 414a4d66, time 15:40:10, line 420; `slow_tests` at line 536 of the .landed.json). That flag
  was recorded on slow#5 (land/slow-tests.json slow#5 `seen_again` entry `"when": "2026-11-15T15:38:05-06:00"`, line 508). Stage 2 adds two unit steps
  that the recheck does not run: zone's unit step (93 s) and tests/unit (112 s).

### The zone step, by file (queue log 20261115-154053-f610f5.log, record c297c1922181's job)
The record holds no per-test durations. Per-file seconds exist only where a script prints its own pytest or
unittest summary.

| # | File | s | Log line |
|---|---|---|---|
| 1 | pytest over `zone` (every test_*.py under zone/tests, integration and validation ones too: 524 passed, 55 skipped) | 185.50 | :11 |
| 2 | zone/tests/integration/land-v55-seat.py | 37.76 | :161 |
| 3 | zone/tests/integration/land-v55-jj-withdraw-real.py | 15.44 | :130 |
| 4 | zone/tests/integration/land-v55-guard.py | 7.90 | :122 |
| 5 | zone/tests/integration/land-v55-folders.py | 7.73 | :118 |
| 6 | zone/tests/integration/land-own-base.py | 4.32 | :63 |
| 7 | zone/tests/integration/land-union-logs.py | 3.35 | :78 |
| 8 | zone/tests/integration/land-v55-landing.py | 1.87 | :134 |
| 9 | zone/tests/integration/land-unblock.py | 1.61 | :74 |
| 10 | zone/tests/integration/land-fixes.py | 1.34 | :44 |

All timed lines of the log (these ten and 13 smaller ones) add up to 273 s. The other 106 s of the 379 s are scripts
that print no time: the 36 bash scripts in zone/tests (buildq-*, slot-*, zone-job*, lane-walls with 106 checks at
:387, zone-guard-*), the scripts land-alpha, land-failing-tests, land-lab, land-test-roots and land-v54, and
zone-tool's own overhead.

Inside the 185.5 s pytest run, the heaviest files from today's single-file records in zone request trees were
these. Each was a different run on a different load, so they rank the files but are not their share of the 185.5 s
(together they add up to more than that):
- test_commit_record.py: 148 s, 11.2 CPU s, load 138.2
  (wo/zone/agent-a9e452c941fe22739/.test-record-729a894766f0.json);
- test_land_v55_slow_zit.py: 117 s, 3.6 CPU s, load 85.5 (same tree, 77c837d2d0c7);
- test_codeteam_jj_rework_divergent_real.py: 88 s, 7.6 CPU s, load 128.3
  (wo/zone/agent-a0ba7b34bb1428a6b/.test-record-f7243ffd3edc.json);
- test_kinds_zit_validation.py: 73 s, 5.3 CPU s, load 83.6 (agent-a9e452c941fe22739, a8ddefd4a1c1).

The same load effect shows on one script: land-v55-guard.py took 47 s in one of these single-file runs, at load
138.6 (9cff4c3b248c), and 7.9 s in this recheck.

## 2. Why each step was reached
Changed files (land/recheck.jsonl row M=414a4d66, line 139): bin/land_v55/close_fixes.py and publish_landing.py (zone code),
tests/unit/land-v55-publish_landing.py and zone/tests/integration/land-v55-close-fixes-leftover.py (zone tests), and
two zone/docs .md files, which reach nothing.

- **zone:** it owns the changed code (teams/codeteam-jj.toml:90-103, `owns`). The team sets no `[land]
  rit_selector`, so this is mode (b) (share/codeteam_zone_steps.py:3-7, :22). In mode (b) a reached zone runs its
  whole integration group over the roots the change reaches; for zone that is the folder `zone` (key `one zone
  owns= group=integration`).
- **cli:** cli declares `deps = ["zone"]` (teams/codeteam-jj.toml:75). Under D422, the folders of a lane's declared
  deps join its scope, so every change to zone code reaches cli (`reach`, codeteam-land:688). cli's lane `test`
  command (:79) cannot be narrowed: it runs tests/runtime (238 tests in 1.20 s, record 3adb26b84d11.log:6) and all
  of tests/run.sh (309 checks, :330), about 143 s together. No cli test names close_fixes or publish_landing
  (`git grep` at 414a4d66).
- **v2:** v2 declares `deps = ["cli", "zone"]` (:48), so it is reached the same way. It ran its whole suite: 887
  tests in 64.78 s. No v2 test names the changed modules either.
- **tests/integration:** `repo_test_steps` (codeteam-land:1648) keeps only the scripts that reach a changed file
  (`reaching_tests`, share/codeteam_reaching_tests.py:52). It returns None, meaning the whole folder, when a changed
  file is named by nothing (:86-87). That applied four times over:
  - The two changed test files are named by no tracked non-doc file (`git grep` at 414a4d66).
  - close_fixes.py and publish_landing.py are named only by their function names, among them as strings in
    bin/land_v55/__init__.py:83-86. A function name matches neither a base name with its `.py` nor an `import` line,
    so they too count as named by nothing (the selector run on each of the four changed files alone returns None).
  - Even with those gaps closed, `bin/codeteam-land` alone reaches all 54 scripts of tests/integration (the
    selector run read-only on this tree, base 6975fa37, whose tests/integration matches 414a4d66).
  - So any change to the landing tool runs the whole folder: 70 pytest tests in 185.26 s (record
    5cdab520777b.log:2), plus 40 scripts.

## 3. Causes, file by file (read at 414a4d66)
- **pytest `zone`, 185.5 s:**
  - Part of it is ZUTs (zone/tests/test_*.py) that zone's unit step already ran at Stage 2; see §4. The record does
    not split the two.
  - The rest is real-sandbox ZITs. test_kinds_zit_validation.py, test_land_v55_slow_zit.py, _slow_publish.py and
    _slow_squash_fixes.py each load tests/integration/test_land_v55_real.py with runpy or import it. That module
    loads codeteam-land, makes a repository seed per module (test_land_v55_real.py:65-95), and builds a fresh
    TeamSandbox for every test (:221-231): real git and jj subprocesses and jj workspaces; the landing tool itself runs in-process (`TeamSandbox.land` calls `cl.main`, :161-177), so no `land` process is started.
- **test_commit_record.py:** a fresh `git init` repo per test (:29-52) and at least two subprocess starts of
  bin/zone-tool per test (`run_test`, then `commit-record`; :55-68), for 19 tests. There is no sleep. It used 11 CPU s in 148 s, so the time is process starts
  waiting on a loaded machine.
- **test_codeteam_jj_rework_divergent_real.py:** a real jj sandbox per test (from zone/tests/validation's
  test_codeteam_jj_real.py), with a squash, a publish and a rework through jj for each case.
- **test_land_v55_slow_zit.py:** a real landing `zit` per test, and a 30 s polling deadline in 0.05 s steps
  (:35-42). The fake test command prints its timing, so no long run is made.
- **land-v55-seat.py, 37.8 s:** its git seed is built once per module (:41-43) and copied per case with
  `shutil.copytree` (:56); a request adds a real `git worktree add` (:89); jj is faked (:73-81).
- **land-v55-jj-withdraw-real.py, 15.4 s:** real jj withdraw on a real repo for each of 5 cases.
- **land-v55-guard.py and land-v55-folders.py, about 8 s each:**
  - land-v55-guard.py: 31 tests over git fixtures.
  - land-v55-folders.py: 34 tests; its git seed is built once per module (:36-53) and copied per case (:61), and
    jj is faked (:77-90).
- **buildq-sched.sh, buildq-restart.sh, slot-queue.sh, zone-job.sh (untimed):** they start real queue runners and
  poll with sleeps of 0.02-0.5 s (23, 15, 12 and 7 lines naming `sleep`). Long sleeps of 120 and 600 s stand in for jobs
  that are killed.
- **tests/run.sh, about 143 s:** cli's v1 shell suite. It builds real git worktrees in a scratch folder and has 21
  `sleep` lines.

## 4. Against Stage 2 today: this is the normal, not an outlier
Zone's Stage 2 rows today up to this order's, summed `ran` of the unit and integration steps (land/landed.log; `line` is the row's line, `time` its `time` on 2026-11-15):

| line | time | order | sum s | zone unit | zone integ | tests/integration | cli | tests/unit | v2 |
|---|---|---|---|---|---|---|---|---|---|
| 381 | 05:28 | ac296e80 | 1089 | 110 | 152 | 495 | 152 | 112 | 68 |
| 382 | 05:32 | ab4c28e9 | 949 | 95 | 103 | 466 | 140 | 102 | 43 |
| 390 | 09:01 | ad31ad4b | 934 | 70 | 96 | 460 | 155 | 103 | 50 |
| 396 | 10:44 | a841de27 | 1028 | 102 | 233 | 392 | 146 | 106 | 49 |
| 401 | 11:38 | a2caa1e5 | 1085 | 140 | 232 | 398 | 156 | 103 | 56 |
| 403 | 11:43 | a847d38d | 1031 | 78 | 230 | 396 | 161 | 110 | 56 |
| 409 | 13:10 | a0d81d8e | 1374 | 138 | 368 | 422 | 203 | 164 | 79 |
| 410 | 13:16 | a3e1a438 | 1316 | 106 | 319 | 434 | 207 | 141 | 109 |
| 411 | 13:24 | ae1ae954 | 1253 | 107 | 320 | 416 | 176 | 148 | 86 |
| 417 | 14:53 | a934f72c | 1192 | 85 | 252 | 443 | 176 | 150 | 86 |
| 420 | 15:40 | a3006040 | 1191 | 93 | 352 | 393 | 171 | 112 | 70 |

- **Every zone Stage 2 today ran over 900 s.** Eight of the ten rechecks since 11:29 that had a tests/integration
  step went over: 1008, 1023, 1080, 997, 1095, 1052, 1052 and 961 s (land/integration-results.jsonl rows by `time`: 11:29:40 line 129; 12:28:58 to 14:30:52 lines 132-136;
  15:01:03 line 138; 15:55:09 line 139); the other two summed 854 and 873 s (11:48:09 and 11:56:39, lines 130, 131).
  Each of the first seven was recorded on slow#5 (land/slow-tests.json slow#5, `"id": "slow#5"`, line 187; its
  `seen_again` entries for them run from `when` 11:29:40, line 346, to `when` 15:01:03, line 490; the record now ends
  at line 544, after later entries). So 16 min is the new normal.
- **What grew is zone's own integration run.**
  - At recheck it went from 89-141 s (01:46-06:11, :109-120) to 173-229 s (07:05-11:03, :121-128), then to
    240-410 s (11:29-15:55, :129-139). These are integration-results.jsonl lines.
  - 06:43, 25df6add: 25 land-*.py scripts moved from tests/integration to zone/tests/integration (V55-23). tests/integration did not shrink by as much:
    424-512 s before (:114-120, 02:58-06:11) against 336-464 s after (:121-139, 07:05-15:55).
  - 13:19-15:55: new real-sandbox ZITs landed. test_land_v55_slow_{zit,publish,squash_fixes}.py at 6f5d8462,
    land-v55-close-fixes-pending.py at b7dccbd9, test_kinds_zit_validation.py at 53d11dd7,
    test_codeteam_jj_rework_divergent_real.py at 6225e836, and this order's land-v55-close-fixes-leftover.py at
    414a4d66.
  - Load alone moves the step a lot. 9f126d76 (11:56) and 3c43f8d5 (12:28) have the same tests (`git diff` empty
    under zone/tests and tests/integration), yet the step ran 243 s and then 309 s.
- **The zone step still runs ZUTs.** The team's kinds switch (D494/D495: an unnamed test is a ZUT, unit run only;
  Stage 2 takes the lead's unit record) is on in the landing tree (414a4d66:teams/codeteam-jj.toml:143; landed as
  kinds-by-name-on, b468bbaf, 14:24). It is not on where the tool reads it:
  - The recheck runner reads /Users/bob/devlop/team-codeteam-jj/design/codeteam-jj/teams/codeteam-jj.toml (the
    launchd plist com.bob.codeteam-recheck.codeteam-jj). That file's `[env]` has no CODETEAM_KINDS_BY_NAME.
  - Main promoted 6975fa37 at 15:55:14 (land/landed.log promote row, time 15:55:14, line 421), and that commit does not hold b468bbaf.
  - The recheck's zone job ran without the switch (env of queue 20261115-154053-f610f5).
  - So the 380 s includes zone/tests/test_*.py and the zone/tests/*.sh scripts. Zone's unit step at Stage 2, which
    runs those same ZUTs, took 70-140 s today and 93 s for this order. That is the size of the repeat (an estimate).
- **Same cause as slow#3-#7?** Partly. As in docs/reports/slow-3.md to slow-5.md, tests/integration runs whole on
  every landing-tool change, and reached lanes run their whole suites. Two things are new:
  - zone's own ZIT run tripled today and now rivals tests/integration;
  - the kinds switch that removes ZUTs from it has landed but is not live.
  slow#1-#2 were cli's lane test (379-401 s), fixed by 102daf1, and cli now takes 111-207 s.

## 5. Options
| Option | What it saves | Cost | Owner |
|---|---|---|---|
| A. Make the landed kinds switch live | Recheck: zone's ZUTs, about 90 s (est.). Stage 2: tests/unit plus zone's unit step, about 200 s | None to build: it is landed and ruled (R-40 item 8; D494/D495). It goes live when b468bbaf reaches the live manifest | orc (promote) |
| B. Mode (a): `[land] rit_selector`, so a lane reached only by deps runs its RITs | cli 111-207 s and v2 43-109 s per recheck and Stage 2, less their RITs | A manifest line. R-39 item 1 already rules it (team codeteam's record: "each team moves to (a) through a manifest RIT selector", docs/RULINGS.md:707). Also cli's test command (teams/codeteam-jj.toml:79) must honour CODETEAM_RIT_SELECTOR (share/codeteam_rit_steps.py:21-25); tests/run.sh does not today | orc (manifest), cli (tests/run.sh) |
| C. Shared fixtures in zone ZITs (one TeamSandbox or seed per module where the cases do not write the same state; one git repo per module in test_commit_record.py) | Unknown. CPU is 4-11 s per file, so the gain is fewer process starts under load | One zone work order per file. Risk: cases that share state start to depend on each other | zone |
| D. Move misfiled tests (rule 11) | No time saved. zone/tests/buildq-*.sh, slot-queue.sh and zone-job.sh run real runner processes with polling sleeps, so they are ZITs in the unit folder. With the switch on they would run only in the unit run | A small move, riding with zone work | zone |
| E. Rule question: R-26 sums `ran` over steps that run side by side (961 s summed, 900 s elapsed here) | Changes the measure, not the tests | A question for Bob | designer |

Separate from the time: slow#8 opened only because the slowest step flipped by 10 s. D499's repeat match takes the
zone and slowest step (share/codeteam_slow_repeat.py:24-25; `step_owner`, codeteam-land:1319-1323). The same causes
will open another follow-up the next time zone's step comes out on top after slow#8's own 24 h window: slow#8 closed by this report at 2026-11-15T16:34:18 (land/slow-tests.json slow#8 `closed`), and until 2026-11-16T16:34:18 a zone flag whose slowest step is `tests zone (zone)` is recorded on slow#8 instead (`reported_repeat`, share/codeteam_slow_repeat.py:14-34, REPEAT_HOURS 24 at :11). Also, slow#5's 24 h window ends at
2026-11-15T20:42:56 (land/slow-tests.json slow#5 `"closed": "2026-11-14T20:42:56-06:00"`, line 234; the window is 24 h from it). After that, the next flag whose slowest step is tests/integration
opens a new follow-up for orc. This is production's code, so it is orc's to raise if wanted.

## Recommendation
**B**, with A going live first since it is already landed. A alone would bring this recheck to about 870 s (est.),
but today's other rechecks (997-1095 s) would stay at about 900-1000 s. B removes the cli and v2 suites from every
zone landing: this recheck would be about 750 s, the others about 730-820 s. That gives a margin over the 900 s
limit without a new rule, because R-39 item 1 already rules a manifest RIT selector. It needs one cli work
order (tests/run.sh honouring the selector) and orc's manifest line. No rule change is needed.
