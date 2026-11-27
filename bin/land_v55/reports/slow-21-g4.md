# slow#21: why land's G4 (`zit land`) took 19.6 min

Work order slow-21-g4-report (codeteam #18311). Evidence: the G4 record at zone/land 5fb03878,
`zwt/land/.test-record-639dd44cc891.json` and its log `.test-record-639dd44cc891.log`. Sections 1 to 4 read that record
as it stood at 5fb03878 (1176 s); later runs of the same key have replaced it at that path. Nothing was rerun to
measure it (rule 11: a test never measures speed); every number in sections 1 to 4 is read from that record and log,
and every cause from the code at 5fb03878. Section 5 has what changed since.

## 1. Time per leg

The run has 85 legs: 84 script legs and one pytest leg of 57 files. The leg times in the log add up to 1173.1 s
against the record's 1176 s: the legs run one after another (`share/codeteam_run_planned.py:95`, one leg at a time
in planned order), so the group's wall time is the sum of its legs.

| # | Leg | Tests | Wall s |
|---|---|---|---|
| 1 | the 57 pytest files in `zone/tests/integration/test_*.py` (one process) | 276 | 488.3 |
| 2 | `land-v55-docs-stamp-g8.py` | 6 | 97.0 |
| 3 | `land-v55-sets-stage12.py` | 8 | 51.2 |
| 4 | `land-v55-sets-landing.py` | 5 | 50.6 |
| 5 | `land-v55-seat.py` | 34 | 41.2 |
| 6 | `land-v55-sets-g4.py` | 4 | 34.1 |
| 7 | `land-v55-sets-g5-origin.py` | 5 | 32.9 |
| 8 | `land-v55-sets-add-member.py` | 5 | 32.9 |
| 9 | `land-v55-sets-join-g1.py` | 5 | 32.6 |
| 10 | `land-v55-sets-cut-after-squash.py` | 2 | 29.7 |
| 11 | `land-v55-prepare.py` | 2 | 25.7 |
| 12 | `land-v55-join-boundary.py` | 2 | 23.9 |
| 13 | `land-v55-sets-skip.py` | 2 | 23.8 |
| 14 | `land-v55-zit-owned.py` | 6 | 22.7 |
| 15 | `land-v55-sets-both-squash.py` | 2 | 19.8 |

`land-v55-sets-join-g1.py` has 14 tests since set-join-after-two-squashes, and took 71.1 s in this order's final run;
section 5 has the current figures.

By size:

| Leg time | Legs | Total s | Share of 1173 s |
|---|---|---|---|
| over 60 s | 2 | 585.3 | 50% |
| 30 to 60 s | 7 | 275.5 | 23% |
| 10 to 30 s | 9 | 180.8 | 15% |
| under 10 s | 67 | 131.5 | 11% |

The ten `land-v55-sets-*` legs plus `join-boundary` (all on the same real jj sandbox, section 3) take 343 s together.
The 67 short legs are each a fresh interpreter; the shortest take 0.2 to 0.6 s, so start-up is a few tens of seconds
of the 131 s, not the problem.

The one failed leg, `land-v52-validate.py` (3.3 s), fails on a test fake, not on time; it is being fixed in another
folder and is left alone here.

## 2. Wall time against CPU time

- Wall 1176 s, CPU 707.1 s: the run used 60% of one core on average, and spent 469 s (40%, 7.8 min) of its 19.6 min
  not on a CPU.
- `cpu_seconds` is user plus system time of the run's reaped child processes (`zone/zone_tool/cmd_test_run.py:189`,
  from `RUSAGE_CHILDREN`); `load_at_start` is the one-minute load average sampled once before the run
  (`cmd_test_run.py:116`, `os.getloadavg()[0]`).
- Load 30.6 on 18 CPUs is 1.7 runnable threads per CPU. Shared out evenly, a runnable process gets about 18 / 30.6 =
  0.59 of a core, and the run got 0.60. That match says most of the 469 s is likely waiting for a CPU, not for disk:
  the run is a serial chain of short git and jj processes, each of which waits its turn when the machine is
  oversubscribed.
- What the record cannot say: the load was sampled once, at the start; the record does not split run-queue waiting
  from I/O waiting; and jj can use more than one thread, so CPU time is not strictly bounded by wall time. The
  estimate is therefore a range, not a figure: on an idle machine the same run would take about its CPU time plus its
  real I/O waiting, so roughly 12 min (707 s) up to somewhat more, against the 15 min limit.
- The zone-tests skill puts integration runs "on the quiet machine"; this G4 ran with the machine 70% oversubscribed.

## 3. Legs over the 60 s integration line

Two legs are over 60 s. Seven more are between 30 and 60 s and share the first cause below.

### 3a. `zone/tests/integration/land-v55-docs-stamp-g8.py`: 97.0 s, 6 tests (seen at 96 to 147 s)

Cause: each test case builds a full team sandbox and runs `codeteam-land` as a real subprocess many times. The first
bullet and the process count below describe the file before C (section 5); the other pointers are to its current lines.
- Before C, `land-v55-docs-stamp-g8.py` had a `Sandbox` subclass whose `land` ran `setup.helpers.LAND` through
  `subprocess.run`, so every land command started a new interpreter and loaded the whole land tool. The shared
  `TeamSandbox.land` it overrode runs `cl.main` in-process instead (`tests/integration/test_land_v55_real.py:156-172`).
- `land-v55-docs-stamp-g8.py:11-26`: the `box` fixture is per test: a copy of the seed repository and remote, a
  commit, two branch moves and a push, before the case starts.
- `land-v55-docs-stamp-g8.py:28-46`: one `prepare` is four land commands (`wo-cut`, `join`, `squash`, `approve`)
  plus a `jj commit`; one `publish` is two more (`land-change`, `land-verdict pass`).
- `land-v55-docs-stamp-g8.py:61`: six cases. Counting the calls in the body: major 12 land commands, catch-up 24,
  failure 12, batch 10, reset 18, api 6: 82 land commands in all; before C each was a `codeteam-land` process of about
  1.2 s.
- Each `land-verdict pass` with `[land.docs] enabled` cuts the stamp in a full jj folder of its own
  (`bin/land_v55/core/docs_pass/cut_publish_stamp.py:15`, paths `["."]`), lands it and removes the folder
  (`cut_publish_stamp.py:35`). In the sandbox the repository is a few files, so the full checkout is cheap here; it
  is the process count, not the checkout size, that costs.
- Since slow-21-fixes (klxznlpz) the file uses the shared in-process `TeamSandbox` (section 5).
- `make public-docs` does not run in this test: the only `[land.docs] after` step it sets is `exit 1`, in the failure
  case (`land-v55-docs-stamp-g8.py:79`, removed again at `:93`). The after step runs at `cut_publish_stamp.py:51`.

### 3b. The 57-file pytest leg: 488.3 s, 276 tests

Cause: not attributable per file from the record. The leg runs without `--durations`, so the log has only its total;
the only per-test durations in the whole log come from `land-v55-zit-owned.py`, which asks for them itself
(`zone/tests/integration/land-v55-zit-owned.py:119`). 276 tests in 488 s is 1.8 s a test on average. From the code:
13 of the 57 files drive real jj sandboxes (`test_kinds_zit_validation.py`, `test_land_v55_batch.py`,
`test_land_v55_fix_folder_real.py`, `test_land_v55_folder_finished_work.py`, `test_land_v55_folder_join_removes.py`,
`test_land_v55_folder_remove_kept_tree.py`, `test_land_v55_folder_widen_real.py`,
`test_land_v55_kong_fix_real.py`, `test_land_v55_slow_publish.py`, `test_land_v55_slow_squash_fixes.py`,
`test_land_v55_slow_zit.py`, `test_land_v55_withdraw_divergent_real.py`, `test_land_v55_zone_move_retry_real.py`),
and are the likely bulk; the record cannot confirm it.

### 3c. Near the line (30 to 60 s): the real jj team sandbox per test

`land-v55-sets-stage12.py` (51.2 s), `land-v55-sets-landing.py` (50.6 s), `land-v55-sets-g4.py` (34.1 s),
`land-v55-sets-g5-origin.py` (32.9 s), `land-v55-sets-add-member.py` (32.9 s), `land-v55-sets-join-g1.py` (32.6 s;
14 tests and 71.1 s in this order's final run, section 5), and below 30 s `sets-cut-after-squash`, `sets-skip`,
`sets-both-squash` and `join-boundary`. They cost 6 to 15 s a test, and most of it is likely setup (the record has
no per-test split):
- `tests/integration/test_land_v55_real.py:73-105`: the Git seed is module scoped, but `sandbox`
  (`test_land_v55_real.py:216`) and every fixture built on it are per test. `TeamSandbox.__init__`
  (`test_land_v55_real.py:118-135`) copies the seed repository and remote, sets hooks, adds the remote and pushes.
- On top of that each test repeats the same land steps before it asserts anything:
  `zone/tests/integration/land-v55-sets-squashed.py:24-42` (`_squashed_set`) runs `wo-cut`, `jj commit`, `join` and
  `squash` for three zones (12 steps) for every `sets-landing` and `sets-skip` test;
  `land-v55-sets-setup.py:110-141` (`_g4_sandbox`) runs a set, two cuts, two commits and four joins;
  `land-v55-sets-setup.py:64-76` (`_set_with_lib_change`) a cut, a folder remove, a cut, a commit, a join and a set. Each land step runs several real `jj` and `git` processes.
- The prepared state cannot simply be copied once per module and reused: the seed is copied "before jj, hooks or
  absolute worktree links exist" (`test_land_v55_real.py:75`), because jj workspaces and Git worktrees record
  absolute paths.
- Since slow-21-fixes these fixtures build once per module and are copied back to the same absolute root before each
  test (section 5), which keeps those paths true.

Two more near the line with other causes:
- `land-v55-seat.py`, 41.2 s for 34 tests (1.2 s each). It fakes jj (`land-v55-seat.py:85`); its per-test cost is the
  seed copy and real `git worktree add` (`land-v55-seat.py:53-57`, `:93`). Which part costs most is not in the
  record.
- `land-v55-prepare.py`, 25.7 s for 2 tests. Each builds a Git repository and a real jj repository
  (`land-v55-prepare.py:23-64`, `cl.ensure_jj_repo` at `:63`) and then cuts zone and request folders with a prepare
  step. No sleep is on that path; where its 13 s a test goes is not in the record.

## 4. Options to bring the group under 15 min

None of these moves a test out of the integration group.

| Option | Saves (estimate from the record) | Owner | Needs a rule or process change? |
|---|---|---|---|
| A. Run G4 when the machine is not oversubscribed, or hold integration runs to the quiet machine the skill names | up to most of the 469 s waiting (section 2): the run's CPU time alone is 11.8 min | build queue / team process | yes: a question for the designer and Bob (below) |
| B. Run the legs side by side: script legs concurrently, and the pytest leg split across workers (for example pytest-xdist `-n`) | the 488 s leg and the 685 s of script legs could overlap; on a machine with free cores the group would approach its longest leg | `share/codeteam_run_planned.py` (shared lane); `zone/zone_tool` (zonetool) | no rule; another lane's code. Each sandbox lives in its own `tmp_path` with its own env (`test_land_v55_real.py:47-58`), but the R-27 checks compare `~/.config/jj` before and after (`_config_kept`, `land-v55-sets-setup.py:39-51`) and would need checking under concurrency. On a loaded machine it adds load rather than removing it, so it pairs with A |
| C. `land-v55-docs-stamp-g8.py`: use the in-process `TeamSandbox.land` instead of the subprocess override, if nothing the test proves needs the real binary | most of the 82 interpreter starts, a large share of its 97 s | land | no |
| D. Build each shared prepared state once and reuse it: a module-scoped prepared sandbox at a fixed path, copied back to that same path before each test (so its absolute workspace paths stay true), or rows that only read the prepared state sharing one sandbox | most of the 6 to 15 s setup per test in the sets legs, of the 343 s across them | land | no |
| E. Fewer sandboxes per file: fold cases that need the same setup into one test's rows where they do not change the state for each other | part of D's saving where D does not apply | land | no |
| F. Add `--durations=0` (or a cap) to the pytest leg, so section 3b's 488 s can be put down to files | none by itself; it finds the next targets | `share/codeteam_run_planned.py` (shared lane), or land's own `zone/tests/integration/conftest.py` for its files | no: it reports, it measures nothing against a target |

C and D are land's own and need no other lane: on this record they come to roughly 5 to 6 min of the 19.6, which
would bring the group to about 13 to 14 min at this load and well under at a quiet one. F should come first, so the
pytest leg's share is known before D is planned for it.

### Questions for the designer and Bob (team codeteam's process)

1. R-35's 15 min limit is measured in wall time. Should a G4 run on a machine at load 30.6 on 18 CPUs count against
   it, or should the limit be read against the run's CPU time, or the run be held for a quiet machine? Recommendation:
   hold integration runs for a load under the CPU count, as the skill's "on the quiet machine" says, and keep the
   15 min limit as wall time on that machine.
2. Should the runner run a group's legs side by side (option B)? It changes how much of the machine one G4 takes and
   so the build queue's slot accounting. Recommendation: yes for the pytest leg once A holds, with the shared and
   zonetool lanes owning the change.

## 5. What slow-21-fixes did (2026-11-26)

Before is land's G4 record at `zwt/land/.test-record-639dd44cc891.json` as it now reads (commit d1642373): 89 legs,
1053 s, cpu 649.7 s, load_mean 24.6. After is this order's final whole-lane run (job 20261126-170416-19b8e5, record
`.test-record-11246cb44d7d.json` in the folder, commit 1d9425f5, clean): PASS, 86 legs, 974 s, cpu 530.9 s,
load_at_start 46.5, load_mean 34.4, on 18 CPUs. The legs differ: the before key also owned `land-path.py`,
`land-recheck-in-tree.py`, `land-v52-validate.py` and `land-v54-guard.py` under `zone/tests/integration` (about 7.0 s of
wall there), which this folder's run did not key (its key named `tests/unit/land-path.py` and
`tests/unit/land-recheck-in-tree.py` instead); the after run has the new `land-v55-module-prepared.py` leg (0.0 s). So
the CPU difference is not all from this order.

- F is answered by zonetool's c7203a54 (in land's history): every pytest leg carries `--durations=0
  --durations-min=0 --rootdir=.` (`zone/zone_tool/cmd_test_one.py:22`, `:109`) and each record keeps `file_seconds`. In
  the before record the pytest leg was 400.4 s; its largest files: `test_land_v55_batch.py` 143.4 s,
  `test_land_v55_g7_fix_forward.py` 52.6 s, `test_land_v55_folder_finished_work.py` 45.7 s,
  `test_land_v55_folder_join_removes.py` 28.6 s, `test_land_v55_g7_run.py` 22.4 s. No land or shared edit was needed.
- C (commit klxznlpz): `land-v55-docs-stamp-g8.py` builds the shared in-process `TeamSandbox`; no case needed the
  real binary. Leg 107.6 s before, 98.1 s after. Run on its own at load_mean 13.4 it took 53.1 s
  (`.test-record-421a0dde9aa9.json`, cpu 38.8 s); that run was on C's edit in the working copy before it was committed
  (its record's commit is the parent 1e0c4038, with clean false).
- D (commits suyzmprn, rltwlryo, woulukrx): `batch` and the sets fixtures `g4_sandbox`, `set_with_lib_change`,
  `shared_partner_commit`, `joined_set`, `skip_prepared` and `landing_prepared` build once per module through
  `land-v55-module-prepared.py` and are restored at the same absolute root for each later test; the sets fixtures keep
  the R-27 `~/.config/jj` check around the build and around each test. Setups of the `batch` users were 79.2 s in total
  before; after, one build per module (3.16 s in batch, 5.33 s in g7_fix_forward, 4.24 s in g7_tool_check) and about
  0.2 to 0.4 s per later test.
- Whole run to whole run, per leg (before -> after, s): docs-stamp-g8 107.6 -> 98.1; the 57-file pytest leg 400.4 ->
  329.8; `test_land_v55_batch.py` 143.4 -> 44.3; `test_land_v55_g7_fix_forward.py` 52.6 -> 41.2; sets-landing 38.5 ->
  16.8; sets-stage12 34.9 -> 24.5; sets-g4 24.0 -> 14.6; sets-g5-origin 24.5 -> 21.3; sets-skip 23.7 -> 14.7;
  sets-cut-after-squash 20.6 -> 16.5; sets-both-squash 17.8 -> 18.5; sets-join-g1 65.3 (13 tests) -> 71.1 (14 tests;
  set-join-after-two-squashes added one). Legs this order did not change moved with the load, for
  example sets-add-member 29.5 -> 51.1, join-boundary 14.3 -> 22.1, join-receipts 8.9 -> 16.6.
- E (folding cases into rows) was not done: each row changes the state it then asserts on, so rows that share a setup
  still need their own copy of it, which D now gives them.
- What is left, and why: the group's own CPU time is now 530.9 s (8.8 min), so its wall time over 15 min (900 s, R-35)
  is waiting for CPUs on an oversubscribed machine (load_mean 34.4 on 18 CPUs; section 2). The rest is option A (run
  integration on a quiet machine: the designer and Bob's question in section 4) or option B (the shared and zonetool
  lanes), not land test changes. The largest legs left are docs-stamp-g8 (98.1 s; at load_mean 13.4 it ran 53.1 s),
  sets-join-g1 (71.1 s), sets-add-member (51.1 s) and `test_land_v55_batch.py` (44.3 s), each mostly its own land and jj
  commands now.
