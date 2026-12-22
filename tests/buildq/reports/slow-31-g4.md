# slow#31: why G4 at zone/buildq cf8e64641 ran 34.7 min

## Summary
The 34.7 min was not test time.
- About half of it was the build queue's wait, which the flag counted as run time.
- The rest was one whole-folder Jin prove run twice at the same time. Jin was meant to be off.
- buildq's own ZITs that ran took 3.5 s in total.

Nothing in buildq's test files needs to change. The two causes sit in the zit environment and in the flag's
accounting.

## Evidence
No zone-tool test record was written for this run (`.test-record-*.json` is missing for both legs). The facts below
come from the build queue's job files and logs:
- `run/queue/20261221-113619-f88d79.{json,log}`: the tests/buildq leg.
- `run/queue/20261221-113619-6ae6f2.{json,log}`: the tests/buildq_program leg.
- `land/landed.log:2449` and `land/slow-tests.json`: the flag itself.

## What ran
Both jobs carry `"jin2": true`.
- The runner therefore started `ccjin prove --level zit` on the whole tree, not `make test-one DIR=...`
  (`lib/dan/buildq/runner/runner_start.py:113-116`, then `runner_child.py:59-61`). The per-DIR scope was ignored.
- Each log holds two answers:
  1. exit 4, `store-not-ready: inventories_of: the store's reads passed their 60 s budget`, with nothing run;
  2. a repeat on the same ticket: `tests 5111, answered 2854, ran 2272`, with Jin's own estimate of "about 7.2 min".
- Both jobs carry the same 5111 result ids, so the two legs were one proof run twice.
- The test bodies that ran took 276.9 s (f88d79) and 284.8 s (6ae6f2). By folder:

| Folder | Tests | Seconds |
|---|---|---|
| tests/unit | 1689 | 206 |
| tests/zone | 338 | 36 |
| tests/runtime | 169 | 20 |
| tests/program | 21 | 7 |
| tests/buildq | 11 | 3.5 (each under 0.41 s; the other 506 were answered from Jin's store) |
| tests/buildq_program | 0 | — |

- Jin chose most of these tests because files outside buildq counted as changed: `lib/dan/zone/ports.py` selected
  1884 tests and `lib/dan/buildq/queue.py` selected 1296. Most were other lanes' ZUTs.
- No file passed the 60 s line. The slowest was land's `tests/unit/test_land_folders_ccwuji_join.py`, at 22-26 s
  for 22 tests.

## Wall time

| Job | Submitted | Started | Finished | Queue wait | Run |
|---|---|---|---|---|---|
| f88d79 | 11:36:19 | 11:53:53 | 12:10:13 | 1053 s | 981 s |
| 6ae6f2 | 11:36:19 | 11:55:43 | 12:10:56 | 1164 s | 913 s |

- The two jobs ran side by side, from 11:53:53 to 12:10:56: 17.1 min.
- The queue was full when they were submitted (`budget used 14 of 14`).
- In each run, about 650-700 s went to Jin's own work: the store retry, inventory and analysis, not test bodies.
- The flag's run_s values, 2038 and 2080, are finished minus submitted.
  - No record was written, so `lib/dan/landing/folders/timings.py:63-64` falls back to `stage2_record`.
  - `step_run_seconds` (`lib/dan/landing/queue/timing.py:31-37`) has no queue wait to subtract, so the wait was
    counted as run time.

## Causes and what removes them

1. **Jin ran with Jin off** (saves the whole 34 min).
   - The manifest said `jin = 0` before the submit, but `job_jin` (`lib/dan/buildq/runner/ccjin_run.py`) asks
     `dan.manifest.reader.uses_jin`.
   - On the old code, `uses_jin` still read Jin as on while `jin.toml` was in root_files.
   - The master-switch fix c5ddb6508 (develop-1.x, 2026-12-21: `[land] jin` as an integer decides alone) changes
     `reader.py` and adds `test_uses_jin_zero_is_off_with_jin_toml`.
   - With it live, the next G4 takes the make path. No buildq change is needed.
2. **The queue wait was counted as run time** (would have made the flag about 17 min). This is the land lane's
   code: `timings.py`'s fallback should subtract the job's own queue wait (its started time minus its submitted
   time), or the Jin path should report that wait.
3. **One prove per DIR on the Jin path ran the same proof twice** (about 15 min of duplicate machine time, though
   not wall time). This is moot while Jin is off. If Jin comes back, zit should send one prove per zone.
4. **Jin's store missed its 60 s read budget, and Jin selected tests across lanes.** These are Jin and Ting matters,
   not buildq tests.

## Tests in the wrong group
- Jin's feedback flags land's `tests/unit/test_land_folders_ccwuji_join.py::test_join_rebases_before_proof_and_carries_own_diff`
  (20.3 s). It drives a real ccwuji sandbox, so it is not a ZUT. That file is land's, and so is the move.
- No buildq test can be judged from this run.

## Also seen
This was the fourth G4 at cf8e64641. The three earlier Jin G4 rows (`landed.log:2439-2441`) carry `result_ids` and
no `passed`, so `standing_zit_pass` (`lib/dan/landing/folders/validation.py:55`) could not reuse them.
