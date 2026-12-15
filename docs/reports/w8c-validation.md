# W8c validation migration

The source is `dan-w8c` at `86fcd2d04`. All 102 validation fragments have been removed. The old directory has two loader inputs for the existing entry. No job body remains there.

## Merge handoff

W8f owns the entry and core loader. At the validation registration point, update the entry namespace with `dan.program.validation.bindings(namespace)` and drop `bin/land_v55/core/validation/{__init__,bindings}.py` when the core loader leaves. The registration needs `pid_alive` and `HERE` up front to preserve the original argument defaults. The remaining inputs are read when a bound job starts because the entry installs some later. The program builds `LandingPorts` from its existing file and process adapters, the system clock, output sinks, process and environment inputs, and named sibling jobs. The jobs themselves never inspect the entry namespace. `Team` describes the existing team argument. No new system port or adapter was introduced.

J6 can replace the ccjin 1.x jobs together in `ccjin.py`. Their caller is `validate._validate_one_row`. The gate still queries both levels before running either, keeps receipts, and checks unproven results. The embedded remote land-check program remains data. Its decoded bytes match the base revision, including the embedded process-monitor script. SHA-256 is `69cf8743ff80d574d93894c9a640259a30fea9f817e4e6591e36e32bde65813f`.

## Source paths and names

Read each old stem as `bin/land_v55/core/validation/<stem>.py` and each destination as `lib/dan/landing/validation/<module>.py`. The right column gives every land name from that module. The entry binds the first `ports` argument for jobs that take it and uses the original object otherwise. The independent inventory in `tests/program/test_validation_bindings.py` checks all 114 package objects, three program-owned names and the previous imported names.

| Old stems | New module | Entry names |
| --- | --- | --- |
| `bisect_landing`, `cmd_alpha_bisect` | `bisect` | `bisect_landing`, `cmd_alpha_bisect` |
| `ccjin_validate`, `ccjin_validation_runs`, `tree_receipts` | `ccjin` | `_ccjin_unproven`, `_ccjin_verdict`, `ccjin_validate`, `ccjin_validation_runs`, `tree_receipts` |
| `alpha_check`, `check_at`, `run_land_check` | `check` | `_drop_origin_refs`, `_unpinned_detail`, `alpha_check`, `check_at`, `run_land_check` |
| `after_promote`, `lfs_pointer_kept`, `move_live_checkout` | `checkout` | `_move_live_checkout_error`, `_owed_restarts`, `_owed_wording`, `after_promote`, `lfs_pointer_kept`, `move_live_checkout` |
| `disk_check`, `disk_floor_gib`, `floor_clean_command`, `remote_free_gib` | `disk` | `DISK_FLOOR_GIB`, `disk_check`, `floor_clean_command`, `remote_free_gib` |
| `apply_validation_findings`, `open_validation_finding`, `validation_zone` | `findings` | `_test_blame`, `apply_validation_findings`, `open_validation_finding`, `validation_zone` |
| `landed_hashes`, `landings`, `last_validated`, `rechecked_commit`, `results`, `stage6_passed`, `validate_due`, `validation_rows` | `history` | `landed_hashes`, `landings`, `last_validated`, `rechecked_commit`, `results`, `stage6_passed`, `validate_due`, `validation_rows` |
| `cmd_alpha_install`, `ensure_land_check`, `install_land_check`, `installed_land_check_digest`, `land_check_digest`, `validate_lock` | `install` | `cmd_alpha_install`, `ensure_land_check`, `install_land_check`, `installed_land_check_digest`, `land_check_digest`, `validate_lock` |
| `loop_processes`, `restart_loops`, `restart_repo_loops`, `wait_loop_exit` | `loops` | `loop_processes`, `restart_loops`, `restart_repo_loops`, `wait_loop_exit` |
| `cmd_migrate_v54`, `migrate_v54_steps`, `move_backlog`, `move_done` | `migrate` | `cmd_migrate_v54`, `migrate_v54_steps`, `move_backlog`, `move_done` |
| `kept_failure_lines`, `mark_failed_rows`, `remote_failure_lines`, `team_validation_tests`, `validation_test_rows`, `validation_tests` | `outcomes` | `kept_failure_lines`, `mark_failed_rows`, `remote_failure_lines`, `team_validation_tests`, `validation_test_rows`, `validation_tests` |
| `check_promotion`, `closing_commit`, `cmd_promote`, `finish_promotion`, `leftover_promotion`, `promoted_notices`, `promotion_coordinators`, `promotion_stamp`, `promotion_target`, `stage7`, `sync_integration`, `unfixed_failures` | `promotion` | `_refusing_step`, `check_promotion`, `closing_commit`, `cmd_promote`, `finish_promotion`, `leftover_promotion`, `promoted_notices`, `promotion_coordinators`, `promotion_stamp`, `promotion_target`, `stage7`, `sync_integration`, `unfixed_failures` |
| `buildq_restart_step`, `drive_buildq_restart`, `request_buildq_restart`, `save_buildq_restart` | `queue` | `_kickstart_labels`, `buildq_restart_step`, `drive_buildq_restart`, `request_buildq_restart`, `save_buildq_restart` |
| `remote_check` | `remote_check` | `REMOTE_CHECK` |
| `cmd_host_release`, `cmd_host_reserve`, `host_reserved` | `reservations` | `cmd_host_release`, `cmd_host_reserve`, `host_reserved` |
| `own_checkout`, `restart_targets` | `restarts` | `buildq_restart_files`, `own_checkout`, `restart_targets` |
| `cmd_validate_run`, `due_validation`, `promote_validated`, `run_validation_tick` | `runner` | `cmd_validate_run`, `due_validation`, `promote_validated`, `run_validation_tick` |
| `manifest_team`, `promote_note`, `refresh_team_lanes`, `request_runner_restarts`, `runner_restart` | `services` | `manifest_team`, `promote_note`, `refresh_team_lanes`, `request_runner_restarts`, `runner_restart` |
| `remove_dead_stages`, `restart_lock`, `running_batch_wos`, `stage_admit`, `stage_holders`, `stage_wos` | `stages` | `remove_dead_stages`, `restart_lock`, `running_batch_wos`, `stage_admit`, `stage_holders`, `stage_wos` |
| `slow_changed`, `slow_new`, `slow_previous`, `slow_re`, `slow_report`, `slow_site` | `survey` | `SLOW_RE`, `slow_changed`, `slow_new`, `slow_previous`, `slow_report`, `slow_site` |
| `ancestry`, `promotion_refused`, `stage6_target` | `target` | `PromotionRefused`, `ancestry`, `stage6_target` |
| `alpha_cfg`, `clone_shell_path`, `probed_toolchain_fp`, `ssh`, `tier_host`, `toolchain_cmd`, `toolchain_fp` | `tier` | `_STDIN_EOF`, `_stdin_script`, `alpha_cfg`, `clone_shell_path`, `probed_toolchain_fp`, `ssh`, `tier_host`, `toolchain_cmd`, `toolchain_fp` |
| `validate_one` | `validate` | `_validate_one_row`, `validate_one` |
| `stage_alive` | `dan.program.validation.bindings` | `stage_alive` aliases the entry’s `pid_alive` |
| `stage_sequence` | `dan.program.validation.bindings` | `_stage_sequence` is a fresh counter per entry |
| `host_reserved` state | `dan.program.validation.bindings` | `_RESERVATION_SAID` is a fresh set per entry |
| `__init__` | `dan.program.validation.bindings` | Registration replaces the old 102-stem order |

The old fragments also imported `clock_text` from `dan.timefmt.display`, `runner_labels` from `dan.model.jobs` and `codeteam_program_modules`. The binding retains the first and the entry already imports the latter two. New support modules are `ports.py` for the input types and `commands.py` for decoded command results and checked exits.

## Calls across worker boundaries

Each location below is in `lib/dan/landing/validation/`. The program supplies these jobs under the original land name unless the table names a qualified source. This list includes callbacks passed to other functions, classes, exceptions and constants. The remaining `ports` fields are program inputs or standard system ports.

| Job and lines | Names supplied by the entry or a sibling |
| --- | --- |
| `bisect.bisect_landing` | `die` (12, 24) |
| `bisect.cmd_alpha_bisect` | `die` (34), `out` (42, 44) |
| `ccjin.tree_receipts` | `git` (17) |
| `ccjin.ccjin_validation_runs` | `ccjin_has_checks` (37), `team_env` (36) |
| `ccjin.ccjin_validate` | `Lock` (87), `find_tool` (75), `hold_receipts` (88), `receipt_files` (86), `receipts_file_set` (86) |
| `ccjin._ccjin_unproven` | `team_env` (123) |
| `check.run_land_check` | `hang_settings` (29), `team_env` (45) |
| `check.check_at` | `git` (75), `now` (66, 71, 86) |
| `check._drop_origin_refs` | `git` (101) |
| `checkout.lfs_pointer_kept` | `git` (27, 29, 30, 32) |
| `checkout.move_live_checkout` | `buildq_dir` (105), `uncommitted` (70) |
| `checkout._move_live_checkout_error` | `git` (118, 122) |
| `checkout._owed_restarts` | `changed_since` (149), `codeteam_program_modules.program_modules` (150) |
| `checkout.after_promote` | `buildq_dir` (195), `codeteam_program_modules.program_modules` (194), `out` (185) |
| `findings.validation_zone` | `is_module_name` (25), `mapped_test_owner` (23), `path_owner` (26) |
| `findings.open_validation_finding` | `landing_fix_note` (62), `load_findings` (41), `published_zone` (43), `save_findings` (56) |
| `findings.apply_validation_findings` | `FindingsLock` (77), `all_findings` (78), `load_findings` (84), `recheck_findings` (78), `save_findings` (88), `update_finding` (92) |
| `history.landed_hashes` | `read_landing_rows` (67) |
| `history.landings` | `read_landing_rows` (73) |
| `install.install_land_check` | `codeteam_tm.exclude` (51), `git` (48), `root_links` (52) |
| `install.cmd_alpha_install` | `die` (92, 102, 107), `root_links` (100) |
| `migrate.cmd_migrate_v54` | `Lock` (16), `die` (12, 14, 21, 23), `git` (22), `integration_holders` (13), `now` (25), `out` (24, 25), `save_record` (26) |
| `migrate.migrate_v54_steps` | `argparse_ns` (40), `cmd_install_hook` (40), `die` (38), `git` (34, 36, 46), `now` (52), `out` (42, 43), `read_recheck` (51), `recheck_row` (52), `record_positions` (49) |
| `migrate.move_done` | `save_record` (61) |
| `migrate.move_backlog` | `now` (89), `out` (65), `safe` (70), `save_record` (72, 90), `touches_zone` (68) |
| `outcomes.validation_test_rows` | `all_findings` (92) |
| `promotion.promotion_stamp` | `StampFailed` (30), `stamp_docs` (28) |
| `promotion.stage7` | `Lock` (68), `now` (78), `out` (74, 75), `save_record` (79) |
| `promotion.check_promotion` | `all_findings` (96), `integration_holders` (100), `move_tip` (89), `out` (102), `set_inner_commits` (92), `stage_rows` (94) |
| `promotion.finish_promotion` | `git` (112), `now` (119), `out` (109), `record_positions` (117) |
| `promotion.sync_integration` | `git` (135), `integration_holders` (131), `out` (127, 128), `record_positions` (139) |
| `promotion.promotion_target` | `all_findings` (163), `move_tip` (160), `set_inner_commits` (163), `stage_rows` (161) |
| `promotion.promoted_notices` | `out` (171), `read_landing_rows` (173) |
| `promotion.promotion_coordinators` | `open_records` (189), `reach` (186) |
| `promotion.cmd_promote` | `NOT_MOVED` (212), `codeteam_jj.commit_of` (206, 219), `die` (203, 206, 212, 223), `v54_unmoved` (211) |
| `queue.request_buildq_restart` | `now` (22) |
| `queue.buildq_restart_step` | `buildq_dir` (32) |
| `reservations.host_reserved` | `HostReservation` (10) |
| `reservations.cmd_host_reserve` | `HostReservation` (23), `die` (25) |
| `reservations.cmd_host_release` | `HostReservation` (31), `die` (33, 35) |
| `restarts.restart_targets` | `codeteam_program_modules.program_modules` (42, 46) |
| `runner.run_validation_tick` | `skip_validation` (32), `unchanged_since_pass` (31) |
| `runner.due_validation` | `halted` (46), `move_tip` (50), `runner_unmoved` (46), `stage_rows` (50), `unchanged_since_pass` (54) |
| `runner.cmd_validate_run` | `line_buffered_stdout` (66) |
| `services.manifest_team` | `Team` (23) |
| `services.request_runner_restarts` | `now` (34), `plist_path` (35), `runner_jobs` (35) |
| `services.refresh_team_lanes` | `codeteam_refresh_lanes.refresh_lanes` (52) |
| `services.runner_restart` | `now` (71) |
| `stages.stage_admit` | `buildq_dir` (33), `die` (43), `now` (37) |
| `stages.running_batch_wos` | `buildq_dir` (94) |
| `survey.slow_changed` | `git` (60) |
| `survey.slow_report` | `now` (95), `zone_of_file` (93) |
| `target.stage6_target` | `Lock` (16), `move_tip` (17), `out` (14, 19), `read_recheck` (18), `set_inner_commits` (25) |
| `target.ancestry` | `git` (40) |
| `tier.tier_host` | `die` (40, 42) |
| `tier._stdin_script` | `die` (84) |
| `validate.validate_one` | `bisect_blame` (49), `sort_failures` (29), `tell_bob` (46) |
| `validate._validate_one_row` | `runs_ccjin` (58) |

The entry also supplies `HERE`, `__file__`, `OWN`, `LAND_TOOL_ENV` and `_land_ports`. Existing team arguments provide configuration, notification and log methods.

### Current readers

These are direct calls and dispatch references in the landing code. The two entries and session modules have no additional direct reads. The session’s own cmd_promote belongs to W7. The shared queue batch also calls stage_admit at `share/codeteam_queue_batch.py:142`.

| Name | Readers relative to `bin/` |
| --- | --- |
| `alpha_cfg` | `land_v55/core/v2_move/cmd_migrate.py:46` |
| `alpha_check` | `land_v55/core/v2_move/cmd_migrate.py:46` |
| `ancestry` | `land_v55/core/docs_pass/collect_stamps.py:4`<br>`land_v55/core/docs_pass/published_stamps.py:5`<br>`land_v55/core/docs_pass/stamp_docs.py:12`<br>`land_v55/core/docs_pass/unpromoted_stamp.py:17` |
| `check_at` | `land_v55/bisect_probe.py:16,20`<br>`land_v55/rerun_alone.py:20` |
| `cmd_alpha_bisect` | `land_v55/core/main/main.py:171` |
| `cmd_alpha_install` | `land_v55/core/main/main.py:170` |
| `cmd_host_release` | `land_v55/core/main/main.py:171` |
| `cmd_host_reserve` | `land_v55/core/main/main.py:171` |
| `cmd_migrate_v54` | `land_v55/core/main/main.py:173` |
| `cmd_promote` | `land_v55/core/main/main.py:172` |
| `cmd_validate_run` | `land_v55/core/main/main.py:172` |
| `disk_check` | `land_v55/bisect_probe.py:15` |
| `drive_buildq_restart` | `land_v55/core/recheck/cmd_queue_run.py:7` |
| `move_live_checkout` | `land_v55/publish_batch.py:82`<br>`land_v55/publish_landing.py:97` |
| `results` | `land_v55/core/v2_move/cmd_migrate.py:10,56,63,65` |
| `runner_restart` | `land_v55/core/recheck/cmd_queue_run.py:8,17,21`<br>`land_v55/core/recheck/cmd_recheck_run.py:12,17,20` |
| `running_batch_wos` | `land_v55/core/queue/queue_rows.py:7` |
| `ssh` | `land_v55/load_average.py:16` |
| `stage6_passed` | `land_v55/bisect_blame.py:61`<br>`land_v55/unchanged_since_pass.py:13` |
| `stage_admit` | `land_v55/core/queue/cmd_land.py:31`<br>`land_v55/core/recheck/run_recheck_tick.py:5` |
| `tier_host` | `land_v55/load_average.py:16` |
| `validation_rows` | `land_v55/bisect_base.py:12`<br>`land_v55/bisect_blame.py:60`<br>`land_v55/sort_failures.py:16` |
| `validation_test_rows` | `land_v55/bisect_probe.py:26` |
| `validation_zone` | `land_v55/core/recheck/recheck_one.py:33`<br>`land_v55/load_fix_request.py:14`<br>`land_v55/sort_failures.py:34,56`<br>`land_v55/touches_test.py:21` |

## Consolidation and Ting

- `history.landed_hashes` and `history.landings` use review’s existing `read_landing_rows`. The identical validation and migration JSONL readers share `history.read_rows`.
- Runner and queue markers share `restarts.write_request`. The two outcome parsers share `outcomes.suite_row`. The queue uses `dan.buildq.launch.buildq_labels`. Lock and file checks reuse `dan.zone.storage`.
- The December 13 candidate export’s zero-based item 40 names the former `buildq_dir` and `queue_dir` duplicate. It was already absent at the assigned base. The entry binds `buildq_dir` to `dan.paths.queue.queue_path` and validation takes that binding.
- Item 19 names the shared core as a hub and lists validation as a dependent. Its implementations belong to the shared-core worker. The table above identifies the remaining program-supplied dependencies. No other candidate mentions this folder.

## Tests and ownership

The land lane owns the new package, program composition, test support, program resolution test and direct unit files. Jin includes the landing root with the existing landing dependencies. The unit land check selects the new files and the remaining unit check excludes them. The layer allowlist is unchanged.

Under `tests/unit/` the following scripts became `test_landing_validation_<suffix>.py`. Mixed files retain the checks that exercise other jobs or the entry.

| Original file | Direct test suffix |
| --- | --- |
| `land-check-remote-env.py` | `environment` |
| `land-failing-tests.py` | `failures` |
| `land-host-reserve.py` | `reservations` |
| `land-slow-new.py` | `survey` |
| `land-v55-promote.py` | `promote` |
| `land-v55-split.py` | `split` |
| `land-v55-tier-shell.py` | `tier` |
| `land-v55-validation-text.py` | `requests` |
| `land-v52-restart.py` | `loops` |
| `land-v52-fixes.py` | `install` |
| `land-v52-promote.py` | `evidence` |
| `land-v55-validation-load-loop.py` | `tick` |

New `stages` and `ccjin` cases exercise admission, cleanup, restart selection, contention, retry and level ordering through Dan's in-memory fakes. Integration fixtures patch the imports actually read by the jobs. The two clone-order checks are now two parameters of one test.

## Verification

Runs used Homebrew Python 3.15 from this worktree with an empty `CODETEAM_MANIFEST`. The integration runs set `CODETEAM_TEST_GROUP=integration`. The full-directory before column below uses the published [W6 merge counts](w6-merge.md#verification). The focused before counts were measured here before editing. Directory and focused selections overlap.

### Focused comparison

| Selection | Before | After |
| --- | --- | --- |
| Explicit land unit scripts and their converted cases | 378 passed, 49 failed, 2 subtests passed | 414 passed, 49 failed, 2 subtests passed |
| Seven integration files under tests/integration | 64 passed | 64 passed |
| Same 25 selected zone integration files | 223 passed, 10 failed | 223 passed, 10 failed |
| Added G9 file | No separate baseline run | 25 passed, 2 known failures |
| Extra admission and toolchain cases | No separate baseline run | 9 passed |
| Layer tests | 67 passed in W6 | 67 passed |

The 49 unit failure IDs match exactly. These explicitly named scripts are outside pytest’s default directory discovery. The failures are in `land-v55-publish_landing.py` (26), `land-v55-publish_batch.py` (16), `land-v55-publish_landing-sets.py` (5), `land-v55-orc.py` (1) and `land-v55-security-held.py` (1). The initial collection excluded two scripts whose top-level runners exited during import. Their converted cases are in the after count, along with new tests.

The 26-file zone integration run had 248 passes and 12 failures. All ten original failure IDs recurred, six in `land-v55-fail_batch-off-path.py`, two in `land-v55-close-fixes-leftover.py`, one in `land-v55-approvals-by-commit.py` and one in `test_land_v55_publish_tells_dependents.py`. The two additional known no-checks G9 cases expect a pass where the 1.x code returns an error. No expectation was relaxed.

The final binding, layer, admission and v5.2 restart check passed all 122 cases after preserving the entry defaults for `stage_holders` and `restart_targets`. All 109 original function names and parameter lists were compared with the package jobs. The registration test checks both default values, the complete name map and state isolation between entry loads. The admission script now guards its standalone runner so pytest can collect it.

### Directory gates

Counts in complete runs are passed / skipped / failed / errors. Each full directory was attempted once. The 590-second limit left some runs without a pytest summary. For these, the after column shows only progress markers at termination and the next column gives completed narrower runs. Progress markers can include subtests.

| Suite | W6 before | W8c after | Separate checks |
| --- | --- | --- | --- |
| tests/program | 144 / 0 / 0 / 0 | 144 / 0 / 1 / 0 | The added binding test passed. The unchanged review-record smoke timed out again alone. |
| tests/unit | 1341 / 0 / 0 / 0 | 1455 / 0 / 0 / 0 | 19 subtests passed |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 | |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 | |
| tests/buildq_program | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 | |
| tests/runtime | 2820 / 26 / 10 / 19 | Cut off with 667 dots, 10 failures and 19 errors | 12 passed across land module loading, landing notes, promotion and refusal |
| v2/tests | 1900 / 241 / 0 / 0 | Cut off with 353 dots and 139 skips | 29 passed across patrol landing, deck landing summary and scheduler restart |
| zone/tests/integration with integration group | Seven known failures supplied, no W6 total | Cut off with 199 dots and 12 failures | 5 passed across local checks, remote G9 and promote restarts. See the 26-file comparison above. |
| lib/dan/contracts/*.py | 329 / 13 / 0 / 0 | Cut off with 19 dots | 120 / 2 / 0 / 0 for files, clock and process contracts |
| zone/tests | 1322 / 340 / 1 / 0 | 1322 / 340 / 1 / 0 | Same real disk probe failure as W6 |

The only default zone failure was `test_codeteam_disk_free_real.py::test_disk_free_gib_on_worktree`, which reported 0.0 GiB. The full runtime failure and error totals visible before termination match W6 numerically. The interrupted run did not produce node IDs, so identity is unconfirmed.

The program failure was `tests/program/test_service_entries.py::test_review_record_loads_zone_tool`. The unchanged test’s 30-second deadline expired in the full run and in three isolated retries. A separate diagnostic run with a disposable repository and the same review event showed the hook waiting in Git’s root lookup. The hook wrote the expected sample PASS record in 33.22 seconds. No hook, program smoke expectation, timeout or golden was changed.

The prospective ownership check used tracked and untracked source files still present on disk. It found 4,512 paths, zero overlaps and 164 unowned paths, all outside lib and v2. The condition references, Jin selection and AST import and effect checks passed, as did Ruff’s F checks and `git diff --check`. No commit or push was made.
