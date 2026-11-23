# slow#16: why agent-adda00a07f89619a0's Stage 2 counted 23.2 min (runtime, 2026-11-23)

Request lead for the runtime lane, work order slow-16-report (codeteam #13821). Follow-up slow#16 (land/slow-tests.json, `id` "slow#16"), opened 08:25:47 for zone runtime on work order agent-adda00a07f89619a0, Stage 2 at a596728d1d (the landing tool's merge of tip f3574c8a onto 0687a313). R-26's limit is 900 s. The follow-up recorded `total_s` 1390.6 with two steps:

| Step | run_s (slow-tests.json) | queued_s |
|---|---|---|
| tests runtime (its lane's test) | 1390.5 | 0 |
| integration tests (tests/integration) | 820.2 | 0 |

No test was run for this report, and no code or test was changed. Sources: the landing record land/wo/agent-adda00a07f89619a0.landed.json (`stage2`), the two build-queue jobs design/codeteam-jj/run/queue/20261123-080239-8b48b9.json and -a8ea71.json, their zone-tool records in land/itest (`.test-record-4e7d5c66adeb.json`/`.log` and `.test-record-5cdab520777b.json`/`.log`), the runner's state file design/codeteam-jj/run/queue-runner.json, and the code at 0687a313. Times are local (-06:00).

## Short answer
The tests did not get slower. The build queue's runner had stopped (last heartbeat 08:00:34), so both steps fell back to running inside zone-tool. In fallback the two steps took turns in the one worktree (land/itest) when they normally run side by side, and the fallback run prints no "queued N s, ran M s" line, so the landing tool counted each step's whole elapsed time, waiting included. The two runs took 431 s (runtime) and 512 s (tests/integration). With the runner up they would also have taken turns (the runner shares job_port, bin/buildq/runner/runner_start.py:10), so R-26 would count about 943 s (512 + 431), over the 900 s limit. tests/integration's 13.7 min is 512 s of run, 207 s before the fallback claimed the job, and 98 s after the run ended. Nothing in this asks for a rule change. The fixes belong to the zonetool and buildq lanes (sections 3 and 5).

## 1. What actually ran, and when
The landing tool started both steps at 08:02:36.6 (`stage2` rows 881-882, zero-based; 882 and 883 counting from 1). From the job and record files:

| | tests/integration | runtime lane |
|---|---|---|
| job | 20261123-080239-a8ea71 | 20261123-080239-8b48b9 |
| submitted | 08:02:39 | 08:02:39 |
| started (claimed by fallback) | 08:06:06 | 08:16:51 |
| record `seconds` (the run) | **512** | **431** |
| finished | 08:14:38 | 08:24:03 |
| landing step ended | 08:16:16.8 | 08:25:47.2 |
| landing `seconds` | 820.2 | 1390.5 |
| wait before the run | 207 s | 852 s |
| tail after the run | 98 s | 103 s |
| `load_at_start` (18 CPUs) | 88.3 | 37.4 |
| `cpu_seconds` | 220.7 | 222.7 |
| job `reason` | fallback: the runner is not alive | fallback: the runner is not alive |

Both records are commit a596728d1d, group integration, PASS. The runtime run started 2 min 13 s after the integration run finished: they ran one after the other.

That day's other Stage 2 runs in land/itest, all run by the runner (`fallback` false), always started the two steps within seconds of each other. The runner serialises the pair too (section 3), so runs of this pair took turns. The runtime lane's whole step took 444-489 s and tests/integration 517-722 s (land/wo/*.landed.json, 01:47 to 04:04). So both runs here were normal length.

## 2. Why the landing tool counted 1390.6 s
R-26's count is right in design and wrong in its input here:
- `slow_tests_flag` (bin/land_v55/core/queue/slow_tests_flag.py) takes the union of the steps' run intervals (D564). Both steps' intervals started at 08:02:36.6, so the union is the longer one: 1390.6 s.
- A step's run time is `step_run_seconds` (bin/land_v55/core/queue/step_run_seconds.py): zone-tool's `ran` if the output gave one, else `seconds` less `queued`. Both come from the line `print_done` writes (zone/zone_tool/print_done.py): `zone-tool: queued N s, ran M s (job ...)`.
- A fallback run goes through `run_here` (zone/zone_tool/run_here.py), which prints only `zone-tool: build queue unavailable (...); running the test here` and never calls `print_done`. With no line, the row has neither `ran` nor `queued` (the landed record confirms both are missing), and the whole elapsed `seconds` counts as run.

So the 852 s the runtime job spent waiting for the tree, and the 207 s before the integration job was claimed, all counted as test time.

## 3. Why the two steps took turns
The runtime job waited because of `claim_fallback` (zone/zone_tool/claim_fallback.py). It only claims a job when `tree_busy` (share/codeteam_tree_busy.py) finds no running job holding the same worktree and port. `job_port` (share/codeteam_job_port.py) gives every key that does not start with `one ` or `slot ` the port `*`, which holds the whole tree. Both Stage 2 keys (`lane runtime test-group=integration` and `repo tests/integration test-group=integration`) get `*`, and both run in land/itest. So in fallback the runtime job waited for the integration job to finish. The runner uses the same `job_port` (bin/buildq/runner/runner_start.py:10), so it serializes these two keys too: slow#17's record shows it (docs/reports/slow-17.md).

## 4. The waits at each end
- **207 s before the integration job started.** Nothing else was running in land/itest at the time. The machine was crowded: many teams' jobs fell back at 08:02-08:03 when the runner stopped (375 fallback jobs with 2026-11-23 tickets by the review's count), and the record's load at start was 88.3 on 18 CPUs. Before it runs, `cmd_job_submit` hashes the tree, runs `guard_run` and waits on `ensure_runner`. The records don't say which of these took the time.
- **98-103 s after each run ended.** The job's `finished` time matches the record (run start plus `seconds`). After that, the landing step's `communicate()` (bin/land_v55/core/landing/step_results.py) went on reading the step's stdout for about 100 s. One likely cause, an inference not tested: in fallback the test runs inside the step's own process tree, so any child it leaves behind keeps the pipe open. The runtime log shows one, tests/run.sh's `sleep` section starting `bash -c "exec -a 'claude --session-id $SID' sleep 120"` (`.test-record-4e7d5c66adeb.log`:218). Under the runner the output goes to a log file and a leftover child holds nothing the landing tool waits on.

## 5. The runner
design/codeteam-jj/run/queue-runner.json shows pid 1840 with its last `beat` at 1795442434 (08:00:34), budget 8/8 in use. That pid no longer exists, and jobs submitted up to 08:36 still say "fallback: the runner is not alive". This is the build queue's (buildq lane). It is still going on, and it slows every team's tests the same way.

## 6. The runs themselves, by file (from the logs; the records have no per-test times)

### Runtime lane step, 431 s (`.test-record-4e7d5c66adeb.log`)
| Part | s | Log line |
|---|---|---|
| pytest over tests/runtime, group integration: 597 passed, 521 deselected | 243.91 | :15 |
| tests/runtime/tests/integration/question-tool.py: 2 passed | not printed | :17-35 |
| tests/run.sh: 315 passed over 11 sections (layout to teardown) | about 185 (the rest) | :36-363 |

The runtime lane's step is its whole integration group because the change is in runtime's own files (bin/land_v55/session/*). That is right: a reached lane would run only its RITs (the 07:40 Stage 2 of another work order ran `rits` in 8 s, record 836cc818f6f5).

### tests/integration step, 512 s (`.test-record-5cdab520777b.log`)
| Part | s | Log line |
|---|---|---|
| `pytest -q tests/integration`: 152 passed | 234.30 | :4 |
| script with "12 passed in 60.38s" | 60.38 | :165 |
| script with "10 passed in 43.59s" | 43.59 | :11 |
| script with "3 passed in 13.28s" | 13.28 | :180 |
| script with "5 passed in 10.82s" | 10.82 | :17 |
| script with "6 passed in 9.04s" | 9.04 | :28 |
| scripts with "5 passed in 8.91s" and "5 passed in 7.03s" (last two) | 15.94 | :188, :190 |
| the other timed script lines | about 48 | |
| untimed scripts (print only PASS lines) | about 77 | |

The command runs pytest over the folder, then 51 scripts one after another (record `command`). Many scripts print nothing that names them, so a timed line can't be pinned to its file name from the log. The whole folder ran: at a596728d1d the step was plain `tests/integration` with no `only=`, the slow-11/slow-12 cause (bin/land_v55 modules are named by no tracked file, so the selector returns the whole folder). It costs about the same either way: the 07:40 run of another work order named 77 files with `only=` and took 529 s (record d2dbd005b1e1).

## 7. The lead from check-manifests-history: loading the tools from source
`bin/codeteam` and `bin/codeteam-land` are loaded with `SourceFileLoader` under `dont_write_bytecode`, so every load compiles their code again. Timed once at load average 110 (not a test run): 1.55-2.54 s for bin/codeteam and 2.09-5.07 s for bin/codeteam-land per load. At normal load that is the 0.7-1.1 s the order quotes.

How often the Stage 2 runs above do it in-process:
- **runtime lane, integration group:** the module-scoped `runtime_codeteam` fixture (tests/runtime/conftest.py:40) in 8 files under tests/runtime/integration, plus per-test loads in test_promote_body.py (1 test) and test_push_up_squash_body.py (2 tests). About 11 loads, so about 8-25 s of the 244 s pytest run. The other bin/codeteam loaders in tests/runtime (test_refresh_live_cwds.py, test_patrol_preamble.py, test_walls_refusals.py and more, 25 files using `runtime_codeteam`) are in no kind folder, so they run in the unit group, not at Stage 2.
- **tests/integration:** 24 files load bin/codeteam or bin/codeteam-land in-process (conftest.py and land-fixes-b.py twice each), so about 26 loads, about 20-50 s of 512 s. Scripts that run the tools as subprocesses pay the same cost per call; those calls were not counted.

So the load cost is real but small next to sections 2-3. It counts for much more in the compile pass (section 8).

## 8. Also seen: 46 min of compile steps before the tests (not counted by R-26)
`stage2` holds 880 compile rows (2759.7 s of `seconds`, run one at a time) and one `repo gates` row (2.4 s), 881 rows in all (2762 s), before the two test steps. That is two passes over the same 440 paths, plus `repo gates`: 07:11:23-07:44:40 (before `queued` 07:44:40) and 07:49:52-08:02:36 (after the merge at 07:49:49). Each row is `compile <zone> (<owned path>)` for every owned path of every reached zone (`reach`: all 8 zones), and each one runs `bin/py-syntax-check` and then `bin/codeteam-land <manifest> tool-check '<path>'` in a fresh process (land/recheck-logs/*-compile-*.log show the command). The median row is 2.5 s, and most of that is loading bin/codeteam-land. This is where the load cost really counts: about 880 loads in one landing. It belongs to the land lane.

## Options, each with its effect
| # | Option | Owner | Effect on this landing |
|---|---|---|---|
| 1 | `run_here` prints the same `zone-tool: queued N s, ran M s (job T)` line as `print_done` after a fallback run (queued = claim time minus submit time) | zonetool | R-26 counts 512 s and 431 s, union about 943 s while they still take turns. Fixes the count for every fallback run. |
| 2 | Let the two Stage 2 keys in land/itest run side by side in fallback and under the runner: give the `lane ...` and `repo ...` keys their own port in `job_port`, which the runner also uses. | zonetool (share/codeteam_job_port.py) | With option 1, about 512 s counted, and the runtime step no longer waits for the integration step. |
| 3 | Find why runner pid 1840 stopped at 08:00:34 and was not restarted; it was still down at 08:36 | buildq | Stops the fallback for every team. With the runner up, the pair still takes turns and counts about 943 s until option 2 lands. |
| 4 | Fallback runs send the test's output to the job log, not the step's pipe, or tests/run.sh's `sleep` section kills its child before it returns | zonetool / runtime (tests/run.sh) | Takes off the 98-103 s tail per step. A runtime follow-up order would cover the run.sh half. |
| 5 | One `tool-check` call per zone with all its paths, and one compile pass per landing rather than one before queueing and one after the merge | land | About 46 min down to a few minutes of elapsed time per landing that reaches every zone. Not counted by R-26. |
| 6 | Cache the tools' bytecode in tests (drop `dont_write_bytecode` for the tool loads, or point PYTHONPYCACHEPREFIX at a temp folder) | runtime / test owners | Saves about 10-40 s per Stage 2 run. Small. Worth doing only together with 5. |
| 7 | Move tests to another group, or split them | none | Not indicated. Both runs were their normal length and in the right group. |

## What this asks for
No rule change: R-26 means run time, and the count went wrong because a fallback run leaves no run-time line. NOTEs for the lanes that own the fixes: zonetool (options 1, 2, 4), buildq (option 3, ongoing), land (option 5). Closes slow#16 when Orc lands it as docs/reports/slow-16.md with `--fixes slow#16`.
