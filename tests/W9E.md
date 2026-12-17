# W9e · Dan tests outside land

## Pass 2 speed results

Measured on 2026-12-14 from `dan-w9e` at `4e420b1de` with uncommitted test changes. The single full run took **65.53 s** wall time, down from 234.85 s. It missed the 60 s target by 5.53 s. **9,212 cases passed, 13 were skipped and none failed.** Pytest also reported 1,979 passing subtests. All 9,225 case IDs were distinct.

All 156 unchanged program cases ran once and passed, including all 90 argv goldens and the detached zone fallback. The layer check passed with no allowlist edits. The 14 port suites had 373 passes and 13 host skips. All 40 Git, 27 Jin and 47 Wuji cases passed. The host denied five Unix socket, three loopback, three launchctl bootstrap, one process enumeration and one priority case.

### Slowest ten in pass 2

JUnit seconds include setup, call and teardown. The first proof includes 25.50 s for the session's recorded Jin project.

| Seconds | Case |
| ---: | --- |
| 34.994 | `lib/dan/contracts/test_ccjin.py::test_proof[ccjin]` |
| 27.155 | `tests/program/test_child_entries.py::test_detached_zone_fallback` |
| 20.459 | `tests/program/test_child_entries.py::test_slot_exec_records_exit` |
| 15.587 | `lib/dan/contracts/test_wuji.py::test_paused_zone[ccwuji]` |
| 12.218 | `tests/program/test_service_entries.py::test_review_record_loads_zone_tool` |
| 11.837 | `tests/program/test_child_entries.py::test_tool_imports[bin/py-syntax-check-0-]` |
| 11.498 | `tests/unit/test_dan_layers.py::test_dan_layers` |
| 11.260 | `lib/dan/contracts/test_wuji.py::test_conflict[ccwuji]` |
| 10.260 | `lib/dan/contracts/test_wuji.py::test_publication[ccwuji]` |
| 10.016 | `lib/dan/contracts/test_ccjin.py::test_failed_check[ccjin]` |

### What changed

- `lib/dan/contracts/program/repo.py` and the Git, Jin and Wuji program fixtures → `lib/dan/contracts/program/git_seed.py` for shared Git initialization. Environment isolation and private copies live in `repo.py`. Each pytest session builds the required templates lazily. Fake cases require no installed binary. Git reuses unborn and committed states. Jin copies the recorded project and private receipt store. Wuji reuses configured, approved and locked-request states. Private lock-test copies repair their linked worktree paths. The paused-zone scenario still creates changes in order.
- `lib/dan/contracts/test_wuji.py::_land` → `land_approved` in the same suite. Both fake histories and the installed adapter's session setup exercise the same approval assertions. Publication, origin movement and merge conflict reuse one approved history.
- `tests/runtime/integration/test_zone_guard_harness_archive.py::harness_tree` → the existing `test_zone_guard_harness_words.py::built`. Removed the duplicate directory and manifest setup. Guard and push-up checks use the same fake files and Git state. The fallback wait advances fake time. Wuji batching tests fill the byte limits with fewer, longer paths.
- `v2/tests/test_deck_fit.py` and `test_deck_middle.py` now reuse invariant panel data. The layout cases cover all 61 room sizes, both layouts, both expansion states and three cursor positions. Repeated motion comparisons use representative alerts. A separate width check covers all 123 alerts. The mail cases check the incremental window against independent counts, including a rewind, and measure retained cache memory for 5,000 old plus 20 recent rows and for 2,000 recent rows.
- Inline Node programs in `v2/tests/test_deck_web_{keys,place,load_check}.py` → `v2/tests/deck_browser.mjs`. The tests share the existing Node interpreter and create an isolated browser context for each load check. Removed eight individual Node launches.
- No production files, program goldens, land tests or allowlist entries changed. No package was added.

### Changes after the timed run

Twenty-one cases outside `tests/program` and the contract suites exceeded 0.5 s during the full run. The longest logic case rendered 68 agent screens in 3.512 s. I separated these screens, grouped the middle-panel room sizes, split the scope-cache scenarios and replayed the 320 deterministic mail edits in independent 40-edit ranges. Each range starts with the preceding window. The guard cases pin the default limits of 1,000 matches, 1,024 zone substitutions and 256 harness substitutions, then exercise smaller limits with controls. The recursion cases restore the interpreter limit after each test. The real shell, browser and adapter contracts still use their interpreters.

The focused follow-up covered 25 test files in five pytest selections with up to three concurrent processes. **1,006 passed, 155 subtests passed, 8.93 s wall time.** No case exceeded 0.5 s. The slowest was the browser key table at 0.194 s. The largest case total for middle layout was 0.055 s, focus caption 0.002 s, mail memory 0.093 s and agent list truncation 0.026 s.

Of the full-run cases above 0.5 s outside the program and port suites, the three outside this recheck were the structural layer scan, the shell mirror program (0.781 s) and the sccache shell entry (0.516 s). The focused result does not establish a full-run ceiling under load. The program cases were already run once, so the full timing above predates the follow-up.

### Measurement and selection

The same 715 paths as the end of pass 1 yielded 713 modules defining cases and two imported guard helpers. I scheduled 34 disjoint pytest selections with up to 16 workers, timing from the first launch through the last exit. The 172-file non-deck v2 selection started at 25.82 s and took 39.71 s, finishing last. All other selections finished by 55.87 s. I prepared a revised schedule in the scratch folder’s `balanced.py` that starts this selection in the first wave. I verified its path and selection inventory without executing the tests again. Its wall time is unknown.

The measured selections, per-case XML and logs are local scratch evidence in `/private/tmp/w9e2.3O8cVy/full/` (`jobs.json`, `<selection>.xml` and `<selection>`). The parent folder contains `wall.log`, `check.log` and the `recheck-*.xml` files. The test command ran from the worktree root with separate temporary directories and the host time zone.

```sh
CODETEAM_MANIFEST= CODETEAM_RIT_SELECTOR= PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 TZ=America/Chicago \
  /opt/homebrew/bin/python3.15 -m pytest -p no:cacheprovider \
  -o 'pythonpath=lib v2 v2/tools scripts' -q --tb=short -rs \
  --durations=0 --durations-min=0.05 --basetemp="$scratch" --junitxml="$report" "$@"
```

---

## Pass 1 historical report

Worktree `dan-w9e` at `cb3019f3d`, 2026-12-14. These changes were subsequently committed in the assigned worktree. The W8 landing implementation, its test subjects, and `tests/program` were left alone.

### Outcome

| Measure | W7 checkout | Full run | Current files |
| --- | ---: | ---: | ---: |
| Python files defining tests | 748 | 714 | 713 |
| Python test definitions | 2,346 | 2,236 | 2,229 |

Static counts use Python AST function names beginning with `test_`, before parameter expansion. Shell files and helpers with no test functions contribute zero. The baseline was read from the assigned commit without running the old suites. The inventory includes the unchanged program directory and the test-one environment case in `tests/zone/unit/test_land_fixes_c.py`. Land fixtures, script tests and tests of the W8 share modules are excluded. Deck presentation of landing records is counted as deck behavior.

The one full run took **234.85 s**. Pytest reported **8,835 passed, 3 failed, 13 skipped**, plus 2,440 passing subtests. The two-minute target was missed. The eight program files ran exactly once. All 90 argv goldens passed. The other seven files passed 65 tests with one timeout. The layer check passed with no change to the production allowlist.

- `tests/program/test_child_entries.py::test_detached_zone_fallback` exceeded the unchanged 30 s subprocess timeout. The scratch job record for `20261214-172506-130768` showed `fallback=true`, `state=done`, `exit=0`, `result=PASS`. Its log contained `1 passed`. The caller timed out, so the test remains failed. I did not rerun or edit it.
- The two parameters of `tests/runtime/test_guard_fixture_modules.py` asserted that the former script loader deleted cached imports. I removed that mechanism-only test after the run.
- The host blocked 5 Unix socket, 3 loopback, 3 launchctl bootstrap, 1 process enumeration and 1 process-priority case. No skip depended on CODETEAM_TEST_GROUP. The skipped adapter cases remain unverified on this host.
- A focused pre-run check exposed a separate W7 issue. `v2/codeteam2/deck_ports.py` substitutes `v1.repo_name_of`, but `lib/dan/runtime/team.py` resolves the imported runtime function directly. A manifest without a repo name triggered `git remote get-url origin` during deck collection. The converted `test_deck_no_git.py` verifies the config reader against fake files for both a clone and a linked checkout. It does not establish that program wiring is fixed.

### Follow-up on changed files only

| Cases | Passed | Passing subtests | Wall time |
| --- | ---: | ---: | ---: |
| Middle panel and screen width budgets | 751 | 79 | 9.48 s |
| Motion, width, mail, agents, focus and screen tables | 297 | 213 | 22.11 s |
| Guards, selectors, build queue clients and zone contracts | 330 | 0 | 11.32 s |
| Deck command, HTTP handler and stagger scheduling | 26 | 21 | 0.56 s |

The middle panel now checks 0–60 available rows across both layouts, three cursor positions and two expansion states. It reuses rendered columns and checks cursor visibility, height and the focus border in the same case. Pinning retains separate whole-screen checks. Focus assertions now cover the two actual dock widths. The mail cache test still measures 5,000 old and 2,000 recent rows. It fixes the fake's time zone and computes each population's timestamps once. The cache allocation check fell from 20.56 s to 0.51 s. The pane tests use FakePanes. The HTTP handler test uses a private real asset directory to cover a file disappearing between listing and reading.

Across the current files, replacing the 89 previous results for the eleven rechecked v2 modules with 1,074 focused passes and removing the two obsolete failures gives **9,820 passing cases, 13 skips and 1 unresolved failure**. This reconciles separate runs. There is no second whole-suite measurement. The two-minute target remains unverified after the edits. Real CLI contracts, parser limit cases, large fixture comparisons and the layer scan explain their runtime in docstrings. The unchanged program tests also include cases over one second.

### Slowest ten in the full run

JUnit case totals include setup, call and teardown. These timings predate the follow-up work above.

| Seconds | Case |
| ---: | --- |
| 60.794 | `v2.tests.test_deck_middle.RenderMiddleTests::test_never_more_rows_than_the_height` |
| 30.163 | `tests.program.test_child_entries::test_detached_zone_fallback` |
| 26.177 | `v2.tests.test_deck_fit.RenderBudgetTests::test_the_focus_caption_keeps_the_state_word_and_age_for_every_cursor` |
| 24.818 | `lib.dan.contracts.test_wuji::test_paused_zone[ccwuji]` |
| 22.214 | `lib.dan.contracts.test_ccjin::test_failed_check[ccjin]` |
| 21.633 | `lib.dan.contracts.test_ccjin::test_proof[ccjin]` |
| 20.557 | `v2.tests.test_deck_collect_messages.CollectTests::test_incremental_messages_cache_memory` |
| 17.517 | `lib.dan.contracts.test_wuji::test_merge_conflict[ccwuji]` |
| 17.473 | `lib.dan.contracts.test_wuji::test_conflict[ccwuji]` |
| 15.381 | `tests.program.test_child_entries::test_tool_imports[bin/py-syntax-check-0-]` |

### Execution and integration

From the assigned checkout root I ran disjoint pytest selections using `CODETEAM_MANIFEST=`, `CODETEAM_RIT_SELECTOR=`, `PYTHONDONTWRITEBYTECODE=1`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1` and the following command shape. Every selection had a private temporary directory. The 22 pytest selections ran with up to 12 processes at a time and shared no test IDs. The two program selections were `test_entry_points.py` and the seven remaining program files. The Git, Wuji and Jin contracts were split by function, keeping all adapter/fake parameters together.

```sh
/opt/homebrew/bin/python3.15 -m pytest -p no:cacheprovider -o 'pythonpath=lib v2 v2/tools scripts' -q --tb=short -rs --durations=0 --durations-min=0.02 --basetemp="$scratch" --junitxml="$report" "$@"
```

- Existing absolute imports of `codeteam2`, `status_counts` and `interface` require the extra pytest roots. The repository default lists only `lib`. I did not change `pyproject.toml` or `jin.toml`. The latter still names retired scripts and contract paths. Production condition references to those contracts also need updates in the following files.
- `lib/dan/CONDITIONS.md`
- `lib/dan/adapters/CONDITIONS.md`
- `lib/dan/fakes/CONDITIONS.md`
- `lib/dan/jin/CONDITIONS.md`
- `lib/dan/manifest/CONDITIONS.md`
- `lib/dan/model/CONDITIONS.md`
- `lib/dan/paths/CONDITIONS.md`
- `lib/dan/policy/CONDITIONS.md`
- `lib/dan/ports/CONDITIONS.md`
- `lib/dan/runtime/CONDITIONS.md`

Fourteen suite/fixture pairs now follow the same test basename. The layer test checks the pairing before exempting those exact files from the runtime filename check. The dependency check still traverses the whole tree. The 61-item Jin batching case uses the real Cjin transport over FakeProc with FakeJin state. Installed Jin is exercised separately on the small projects. The batch case does not independently validate the installed tool's batching policy.

### Shared setup and duplicate removal

- `tests/runtime/conftest.py` → `lib/dan/testing/runtime.py` for runtime and patrol session ports. Patrol now exercises the session process port. The old script and module cache loaders are gone from the runtime fixtures.
- `tests/zone/{unit,integration}/conftest.py` → `tests/zone/conftest.py` and `lib/dan/testing/zone.py` for fake checkouts, receipt teams and child process observations.
- `v2/tests/conftest.py` → `v2/tests/loop_support.py` for explicit imports of shared loop, screen and deck helpers. Pytest fixtures remain in conftest. The separate FakeDeckHerdr was removed in favor of FakePanes. Motion switch policy runs in `test_deck_motion.py`. Disk recovery moved from `test_loop_program.py` to `test_disk_watch.py`. The existing capacity table handles the hostile path and fractional GiB cases.
- Pane identity, SQLite migrations, launchd retry and nonempty index lock coverage now live in their contract suites. The individual merged or removed paths are below.
- The remaining shared W8 conftest sections still contain legacy share-path and loader setup. I did not change those land fixtures. Some deck collector fixtures still use program readers over temporary file trees. The standalone shell and Node checks run their respective interpreters. The suite has not been certified as uniformly fake-only.

### Moves and consolidations

- `tests/integration/cargo-folders.py` → `tests/integration/test_cargo_folders.py`
- `tests/integration/prune-reused.py` → `tests/integration/test_prune_reused.py`
- `tests/integration/rit-selector-export.py` → `tests/integration/test_rit_selector_export.py`
- `tests/unit/kinds-switch.py` → `tests/unit/test_kinds_switch.py`
- `tests/unit/lock-reach.py` → `tests/unit/test_lock_reach.py`
- `tests/unit/reached-roots.py` → `tests/unit/test_reached_roots.py`
- `tests/unit/reached-zone-steps.py` → `tests/unit/test_reached_zone_steps.py`
- `tests/unit/rit-command.py` → `tests/unit/test_rit_command.py`
- `tests/unit/runner-down-note.py` → `tests/unit/test_runner_down_note.py`
- `tests/unit/slow-repeat.py` → `tests/unit/test_slow_repeat.py`
- `tests/unit/unit-record-refusal.py` → `tests/unit/test_unit_record_refusal.py`
- `lib/dan/contracts/ccjin.py` → `lib/dan/contracts/test_ccjin.py`
- `lib/dan/contracts/clock.py` → `lib/dan/contracts/test_clock.py`
- `lib/dan/contracts/files.py` → `lib/dan/contracts/test_files.py`
- `lib/dan/contracts/git.py` → `lib/dan/contracts/test_git.py`
- `lib/dan/contracts/launchd.py` → `lib/dan/contracts/test_launchd.py`
- `lib/dan/contracts/mailstore.py` → `lib/dan/contracts/test_mailstore.py`
- `lib/dan/contracts/net.py` → `lib/dan/contracts/test_net.py`
- `lib/dan/contracts/panes.py` → `lib/dan/contracts/test_panes.py`
- `lib/dan/contracts/patrol.py` → `lib/dan/contracts/test_patrol.py`
- `lib/dan/contracts/proc.py` → `lib/dan/contracts/test_proc.py`
- `lib/dan/contracts/session.py` → `lib/dan/contracts/test_session.py`
- `lib/dan/contracts/team.py` → `lib/dan/contracts/test_team.py`
- `lib/dan/contracts/wuji.py` → `lib/dan/contracts/test_wuji.py`
- `lib/dan/contracts/zone.py` → `lib/dan/contracts/test_zone.py`
- `lib/dan/contracts/program/ccjin.py` → `lib/dan/contracts/program/test_ccjin.py`
- `lib/dan/contracts/program/clock.py` → `lib/dan/contracts/program/test_clock.py`
- `lib/dan/contracts/program/files.py` → `lib/dan/contracts/program/test_files.py`
- `lib/dan/contracts/program/git.py` → `lib/dan/contracts/program/test_git.py`
- `lib/dan/contracts/program/launchd.py` → `lib/dan/contracts/program/test_launchd.py`
- `lib/dan/contracts/program/mailstore.py` → `lib/dan/contracts/program/test_mailstore.py`
- `lib/dan/contracts/program/net.py` → `lib/dan/contracts/program/test_net.py`
- `lib/dan/contracts/program/panes.py` → `lib/dan/contracts/program/test_panes.py`
- `lib/dan/contracts/program/patrol.py` → `lib/dan/contracts/program/test_patrol.py`
- `lib/dan/contracts/program/proc.py` → `lib/dan/contracts/program/test_proc.py`
- `lib/dan/contracts/program/session.py` → `lib/dan/contracts/program/test_session.py`
- `lib/dan/contracts/program/team.py` → `lib/dan/contracts/program/test_team.py`
- `lib/dan/contracts/program/wuji.py` → `lib/dan/contracts/program/test_wuji.py`
- `lib/dan/contracts/program/zone.py` → `lib/dan/contracts/program/test_zone.py`
- `zone/tests/statusline.sh` → `zone/tests/test_statusline.py`
- `zone/tests/lane-walls.sh` → `zone/tests/test_lane_walls.py`
- `zone/tests/integration/test_codeteam_ccwuji_move_zones_docs_real.py` → `zone/tests/test_move_zones_docs.py`
- `zone/tests/integration/test_codeteam_disk_free_real.py` → `zone/tests/test_codeteam_disk_free.py`
- `tests/buildq_program/test_slot_startup.py` → `tests/buildq/slot/test_slot_startup.py`
- `tests/buildq_program/test_cargo.py` → `tests/buildq/slot/test_cargo_rebuild.py`

### Deletions

- `tests/runtime/integration/test_picks_a_case_chain.py` — Merged the duplicate shell selector chain into test_picks_a_case.py, without CLI loading.
- `tests/runtime/integration/test_orc_package_refusal_copied_hooks.py` — Only tested module-cache manipulation and copied import paths.
- `tests/runtime/tests/integration/test_pinned_git.py` — Only tested the retired pinned_git subprocess fixture.
- `tests/zone/unit/test_zone_tool_conftest_groups.py` — Only exercised the removed collection skip hook.
- `tests/integration/test_mail_route_bare_team.py` — The symlink, scratch namesake and outbox cases already run on fake files in test_codeteam_mail_route.py.
- `tests/runtime/case_picked.sh` — No shell case runners remain. Literal matching and case extraction are covered directly in pytest.
- `tests/runtime/cases_start.sh` — No shell case runners remain. Literal matching and case extraction are covered directly in pytest.
- `tests/zone/unit/conftest.py` — Moved runner and receipt fixtures to the common zone conftest.
- `tests/zone/integration/conftest.py` — Replaced Git seed copies, script binding, child runners and lock fixtures with the shared in-memory checkout.
- `tests/zone/integration/test_team_templates.py` — Only tested Git maintenance and copy exclusions in the removed real checkout fixture.
- `tests/zone/integration/test_zone_tool_ccjin_team.py` — Default group and no local command already run in test_receipt_team.py::test_ccjin_team_test.
- `tests/zone/integration/test_zone_tool_no_tests_run.py` — Group propagation already runs on the fake process table in unit/test_zone_tool_no_tests_run.py.
- `tests/zone/integration/test_ccjin_widen_ccwuji_real.py` — Widen, run, narrow and restoration on error already run in test_ccjin_widen_call.py.
- `tests/zone/integration/test_widen_record.py` — The request boundary and own-file changes already run on fake Git in test_widen_request.py.
- `tests/zone/integration/test_zone_tool_fallback_client_kill.py` — The detached fallback is covered by test_detached_zone_fallback and test_fallback_child_killed_records_signal.
- `tests/zone/integration/test_zone_tool_ccjin_caller_env.py` — Merged the caller-environment key scenarios into test_ccjin_key_words_receipt.py.
- `tests/zone/integration/test_ccjin_narrow_receipt.py` — Merged receipt separation into test_ccjin_key_words_receipt.py. Empty selections have test_narrowed_no_run.py.
- `tests/zone/validation/test_queue_runner_parent.py` — PID 1 polling duplicated the new-session assertion in QueueRunner.launch and the Proc detached contract.
- `zone/tests/validation/test_hook_decisions.py` — Identical recorded cases run with fake Git, files and clock in test_zone_guard_decisions.py.
- `tests/validation/hang-orphan-reaped.py` — The launchd polling harness duplicated the hang rule in test_hang.py and descendant termination in the Proc contract.
- `zone/tests/integration/test_codeteam_ccwuji_core_real.py` — Version negotiation already runs in test_wuji.py::test_setup.
- `zone/tests/integration/test_codeteam_ccwuji_folders_real.py` — Only tested error reporting by the retired CLI seed fixture, outside Dan.
- `zone/tests/integration/test_codeteam_ccwuji_seed_config.py` — test_wuji.py::test_guard_setup checks evidence on both ports. Maintenance flags belonged to the Git seed.
- `zone/tests/integration/test_codeteam_jj_widen_state_real.py` — test_widen_request.py covers the rebased ownership boundary over fake history.
- `zone/tests/integration/test_codeteam_stale_index_lock_real.py` — Moved index lock preservation into the Wuji adapter contract alongside stale cleanup.
- `zone/tests/integration/test_codeteam_hang_py39.py` — Only probed a legacy interpreter. Settings, CPU parsing and sampling have direct tests in test_hang.py and test_hang_rule.py.
- `zone/tests/integration/test_codeteam_pid_alive.py` — Real PID and reaping checks belong to the Proc contract, including test_signals.
- `zone/tests/integration/test_codeteam_kinds_pytest.py` — Removed nested pytest and group-skip scaffolding. Group selection runs in test_kinds_switch.py.
- `zone/tests/validation/test_hook_worktree.py` — Detached warm and inherited lock descriptor are asserted by test_warm_lock_record.py, without process polling.
- `tests/integration/test_quiet_seed.py` — Only exercised the disposable Git seed used by the old harness.
- `v2/tests/test_herdr.py` — Removed legacy Herdr launch module patches and kernel locks. Launch lifecycle and deadlines run in the Panes and Launchd contracts.
- `v2/tests/test_herdr_client.py` — Old Herdr.run transport mocks duplicated action tracking, command and label cases in test_panes.py and test_jobs.py.
- `v2/tests/test_herdr_process_birth.py` — Replaced real process lifetime probes with the Proc birth contract.
- `v2/tests/test_herdr_agent_process.py` — Moved foreground argv and missing leader coverage to test_panes.py::test_foreground_agent.
- `v2/tests/test_herdr_agent_identity.py` — Merged PID and birth checks into test_panes.py::test_foreground_agent.
- `v2/tests/test_herdr_foreground_leader.py` — Replaced private helper patches with the shell and missing-group cases of test_foreground_agent.
- `v2/tests/integration/test_store_recent.py` — Unicode sender versus exact target matching already runs on SQLite and memory in test_mailstore.py::test_history.
- `v2/tests/integration/test_store_sqlite.py` — Merged migration controls into test_mailstore.py. Lifecycle, dropping, guarded updates and settling already run on both stores.
- `v2/tests/integration/test_cmd_say_link_delivers.py` — test_cmd_say_link.py already asserts destination argv, prefix, status and link logging. Removed duplicate CLI and SQLite setup.
- `tests/runtime/test_guard_fixture_modules.py` — Only asserted that the retired script loader evicted strip_prefix and joined_line from sys.modules.

### Full-run selections

| Selection | Pytest result |
| --- | --- |
| ccjin0 | 10 passed in 29.50s |
| ccjin1 | 8 passed in 25.92s |
| ccjin2 | 9 passed in 20.78s |
| contracts | 259 passed, 13 skipped in 10.75s |
| git0 | 20 passed in 14.15s |
| git1 | 20 passed in 16.28s |
| lib-dan-tests | 10 passed in 0.30s |
| tests-buildq | 377 passed in 8.68s |
| tests-integration | 141 passed in 5.79s |
| tests-program0 | 90 passed in 72.74s (0:01:12) |
| tests-program1 | 1 failed, 65 passed in 116.82s (0:01:56) |
| tests-runtime | 2 failed, 2688 passed in 50.61s |
| tests-unit | 1117 passed, 49 subtests passed in 17.95s |
| tests-zone | 928 passed in 17.22s |
| v2-tests | 2123 passed, 2391 subtests passed in 210.66s (0:03:30) |
| wuji0 | 3 passed in 25.41s |
| wuji1 | 10 passed in 29.96s |
| wuji2 | 5 passed in 28.60s |
| wuji3 | 7 passed in 28.16s |
| wuji4 | 9 passed in 28.10s |
| wuji5 | 13 passed in 28.63s |
| zone-tests | 923 passed in 14.51s |
