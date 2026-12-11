# slow#13: rule13-batched-landing's Stage 2 ran 16.0 min of tests

Request lead for Coord-zone, 2026-11-17. Follow-up slow#13 (codeteam #4808), opened for zone at 18:16:25 on work
order agent-a0d4d23d9e7ded4ea (feature rule13-batched-landing), Stage 2 at 8e85f321b0, base 45b31c4b
(/Users/bob/devlop/team-codeteam-jj/land/slow-tests.json:1197; land/wo/agent-a0d4d23d9e7ded4ea.json, which has
not landed). R-26's limit is 900 s; the run counted 961 s (`slow_tests` `total_s`, `limit_s`). Per Orc #4813 this is
a short report: docs/reports/slow-12.md (landed 766c9045) covers the same causes for the same kind of change, so it
is cited, and this report adds what is new. It changes no test, no code and no rule. No test was run for it.
T below is /Users/bob/devlop/team-codeteam-jj/wo/zone/agent-a0d4d23d9e7ded4ea, where zone-tool kept the records
(`T/.test-record-<id>.json` and `.log`). slow-tests.json is rewritten live: its line numbers were read at
2026-11-17T18:28, and the follow-up's `id` beside them is the anchor.

## Short answer
The same two causes as slow-12, plus one that is new. (1) The change reached the whole of tests/integration (59
files), and R-26 adds up steps that ran side by side. Both are in production's code, where D562 and D554 are decided and
queued, not committed (slow-12.md, "Cause 1" and "Cause 2"). (2) New: zone's own step grew from 264 s to 482 s
today, and one new file, test_land_v55_batch.py, is an estimated 103 s of it. Zone's step (482 s) beat
tests/integration (472 s) by 10 s, so the follow-up opened for zone, the same flip as slow#8 (slow-8.md, "Short
answer").

## 1. Where the 961 s went
The 961 s is the sum of each step's `ran` (R-26, waits excluded; slow-8.md section 1), not elapsed time. The steps
(land/wo/agent-a0d4d23d9e7ded4ea.json `stage2` and `slow_tests`; the same three are at slow-tests.json:1207-1223):

| Step | ran s | queued s | Record | record s | CPU s | Load at start (18 CPUs) |
|---|---|---|---|---|---|---|
| tests zone (zone) | 482 | 58 | c2821a7da194 | 481 | 168.9 | 40.7 |
| integration tests (tests/integration) | 472 | 1 | 5cdab520777b | 470 | 122.1 | 36.0 |
| rits cli (its lane's test) | 7 | 1 | a61823a76bb2 | 4 | 2.3 | 36.0 |
| **sum of ran** | **961** | | | | | |

The 58 compile steps and `repo gates` (59 `stage2` rows, 28.1 s of `seconds`) have no `ran` and are not counted.
All three records have commit 8e85f321b0 and group integration, with kinds by name. The change reached cli, v2 and
zone (`reach`, `zones`), but no v2 step and no unit step ran: this team's Stage 2 runs the integration group only
(slow-10.md, section 1). The 37 changed files (`files`) are bin/codeteam-land, bin/land_v55/__init__.py, 17 more
bin/land_v55 modules, 15 tests/unit/land-v55-*.py, zone/tests/integration/test_land_v55_batch.py and two zone/docs
.md files.

### Elapsed time was 538 s, and the overlap can be read back
slow-12.md ("Cause 2") says the landing record keeps no start times, so the overlap of parallel steps "can't be
read back". The zone-tool records give it: zone-tool writes `time` as the run's start and `seconds` from that start
(/Users/bob/devlop/codeteam/bin/zone-tool:632-633).
- tests/integration: started 18:07:10, 470 s, so it ended about 18:15:00 (record 5cdab520777b).
- zone: started 18:08:07, 481 s, so it ended about 18:16:08 (record c2821a7da194).
- cli: started 18:07:10, 4 s (record a61823a76bb2).

So the integration and zone steps overlapped for about 413 s (18:08:07 to 18:15:00), and the union of the run
intervals is 18:07:10 to 18:16:08, about 538 s. Under production's planned union counting (D554, slow-12.md) this
Stage 2 would count about 538 s, under 900. This is an estimate from the record times; the landing tool itself still
sums.

### The zone step, by file (T/.test-record-c2821a7da194.log)
The record holds no per-test durations. The log opens with 27 unit-group scripts skipped (:1), and pytest selected 233
tests and deselected 477 (:4). Per-file seconds exist only where a script prints its own summary. The ten slowest:

| # | File | s | Log line |
|---|---|---|---|
| 1 | pytest over `zone` (233 passed, 477 deselected) | 337.31 | :9 |
| 2 | zone/tests/integration/land-v55-seat.py | 38.14 | :216 |
| 3 | zone/tests/integration/land-v55-jj-withdraw-real.py | 16.36 | :185 |
| 4 | zone/tests/integration/land-v55-folders.py | 8.21 | :169 |
| 5 | zone/tests/integration/land-v55-guard.py | 7.34 | :177 |
| 6 | zone/tests/integration/land-union-logs.py | 3.54 | :113 |
| 7 | zone/tests/integration/land-own-base.py | 3.18 | :81 |
| 8 | zone/tests/integration/land-v55-landing.py | 1.92 | :189 |
| 9 | zone/tests/integration/land-unblock.py | 1.49 | :109 |
| 10 | zone/tests/integration/land-wo-cut-stale.py | 1.31 | :224 |

The timed lines of the log add up to about 425 s of the 481 s. The scripts timed in slow-8.md section 1 took about the same
time as then (land-v55-seat.py 37.76 s there, 38.14 s here), so the growth is in the pytest run: 185.50 s in
slow-8.md (table row 1), 337.31 s here, at a lower load (94.0 there, 40.7 here).

### The integration step
Its command (`T/.test-record-5cdab520777b.json` `command`) runs pytest over all of tests/integration and then 40
scripts. `git ls-tree` of 8e85f321b0 shows 59 files in tests/integration (19 test_*.py and 40 others), so every one
ran. pytest took 266.23 s for 88 tests (log :3).

## 2. Why the whole folder: the same cause as slow-12
Not re-run here. slow-12.md ("Cause 1") ran production's `reaching_tests` on the same base and found that
bin/codeteam-land reaches 56 of the (then) 58 scripts, and that a file nothing names returns the whole folder
(/Users/bob/devlop/codeteam/share/codeteam_reaching_tests.py:86-87). This change touched bin/codeteam-land, 17
bin/land_v55 modules and 15 tests/unit files, so it is the slow-12 cause again (and slow#11, slow-11.md:149).
D562 and D554 were not committed at production d200a6f per slow-12.md; this report did not re-check that.

## 3. New: test_land_v55_batch.py (6 ZITs, added by rule13)
Its own record, T/.test-record-e49b16f41abd (commit 889251be, an earlier rule13 commit; group integration): "6 passed
in 102.71s" (log), `seconds` 103, CPU 43.5 s, load 45.3. Between 889251be and 8e85f321b0 the file changed only in
assertion lines and one `capsys.readouterr()` call (`git diff 889251be 8e85f321b0`), so the fixture is the same. It
was a separate run on a different load, so its share of the 337.31 s pytest run is an estimate: about 103 s, roughly
21% of the zone step's 481 s.

Cause, from reading the file at 8e85f321b0:
- The `batch` fixture (:36-92) has no scope, so it is built again for every one of the 6 tests (one test is
  parametrized twice, :95).
- Each build loads bin/codeteam-land fresh (:47-51), makes a bare git remote (:54) and a git repo with 4 zone seeds
  that it commits and pushes (:55-64), creates a jj repo (:75-76), then for each of 3 zones adds a zone folder
  (:82), records a change (:84), makes a jj squash (:85) and approves it (:88).
- The landing tool runs in-process (`cl.main` through `invoke`, :28-33), as in slow-8.md section 3 on
  test_land_v55_real.py. The fixture's own git and jj calls (`box.git`, `box.jj`; :54-64, :76, :81) run through
  `Sandbox.run` from zone/tests/validation/test_codeteam_jj_real.py (:73, :86, :94 there; `_real._record`, :84 here,
  is :376-379 there). `add_zone_folder` (:82) and `squash` (:85) take no `run=`, so share/codeteam_jj.py `_run`
  (:67-79, `(run or subprocess.run)`) starts jj itself; the landing commands run through `cl.main` start jj
  (codeteam_jj, no `run=`) and git (bin/codeteam-land `run`, :179-182) processes directly.
- Each test then runs `land-change` and, in most, `land-verdict` on top (:100, :114, :167, :208, :249).

I did not time the fixture apart from the test bodies, so how much of the 103 s is setup is not known. CPU was 43.5 s
of 103 s, so part of it is waiting on process starts under load.

## 4. Against today's zone landings: the zone step has nearly doubled
Zone rows of land/landed.log that have a `tests zone (zone)` step (`ran`; queued in brackets where large):

| line | time | hash | zone step s | tests/integration s |
|---|---|---|---|---|
| 552 | 06:04 | c88a3d7c | 264 | 342 |
| 559 | 07:39 | 6f702934 | 283 | 353 |
| 570 | 11:40 | 8e671876 | 334 | 413 |
| 583 | 13:53 | 55645bf4 | 340 | 418 |
| 595 | 16:13 | 2fddb7ff | 404 (queued 1023) | 513 (queued 723) |
| 597 | 16:15 | 6425e0b1 | 412 (queued 1169) | 480 (queued 1199) |
| rule13 | 18:08 | 8e85f321 | 482 | 472 |

- **tests/integration stays in a band.** In every row of landed.log today that ran the whole folder it ran 309-513 s.
- **The zone step grew by 218 s since 06:04.** c88a3d7c is an ancestor of 8e85f321b0, and `git diff --stat c88a3d7c
  8e85f321b0 -- zone/tests/integration` shows 8 files, 659 insertions and 7 deletions: test_land_v55_batch.py (+273),
  test_land_stage3_security_fix_forward.py (+91), test_land_v55_publish_tells_dependents.py (+62),
  test_land_v55_sent_back_open_rounds.py (+113 -1), land-team-skills-tracked.py (+82), and three small edits. The
  batch file is an estimated 103 s of the 218 s; the others' durations are in no record.
- **Not a busy run.** Queued time was 58 s and 1 s, and the load at start was 40.7 and 36.0, against 94-126 in
  slow-8.md section 1. Sum counting alone put it over: 482 + 472 + 7 = 961.
- **So 16 min is the new normal for zone landings that reach the landing tool,** as slow-8.md section 4 found for
  its day. It is higher now because zone's step grew while tests/integration stayed within 309-513 s.

## 5. Options
| Option | What it saves | Cost | Owner |
|---|---|---|---|
| A. Nothing new for the reach and the sum: take D562 and D554 when production commits them | Union counting would count this run at about 538 s (est.). D562 does not narrow bin/codeteam-land's reach (slow-12.md) | None here | production, orc |
| B. A per-module seed for test_land_v55_batch.py: build the git and jj sandbox once and copy it per test, as land-v55-seat.py and land-v55-folders.py do for git (slow-8.md section 3) | Part of the estimated 103 s. Under sum counting the run stays over 900 s unless it saves more than 61 s | One zone work order. Risk: the batch fixture uses a real jj repo, and copying one may share state or paths (not checked) | zone |
| C. A rule question for Bob | Nothing needed: slow-12.md asks for no rule change | None | designer |

**Recommendation: A.** The zone step is growing, but under D554's union this run counts about 538 s, well under 900.
B is an optional small zone order, worth doing only if the zone step keeps growing once D554 is in.

## Next follow-up (qualified by D499)
slow#13 opened because no zone follow-up with first step `tests zone (zone)` had closed within 24 h before 18:16:25:
slow#8 closed 2026-11-15T16:34:18 (slow-tests.json, `closed`), and slow#12 belongs to zone orc
(/Users/bob/devlop/codeteam/share/codeteam_slow_repeat.py:14-34, REPEAT_HOURS 24 at :11). After this report closes
slow#13, for 24 h a zone flag whose slowest step is `tests zone (zone)` is recorded on slow#13. A flag whose slowest
step is tests/integration in zone orc is recorded on slow#12 until 2026-11-18T16:13:45 (`closed`, slow-tests.json
:1193). Beyond those windows the same causes open new follow-ups.
