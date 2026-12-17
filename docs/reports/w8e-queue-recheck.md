# W8e queue and recheck

The base is `dan-w8e` at `86fcd2d04`. The 79 queue files and 30 recheck files in the two original ORDER tuples define 122 names. With the two original initializers, this accounts for all 111 assigned paths. The 20 implementation modules share the files, clock and process protocols in `dan.landing.queue.ports.LandingPorts`. Its fourth field is the zone-tool path. The tests use the existing contract fakes through `dan.testing.landing_queue.queue_ports`. No protocol or adapter was added.

## Merge instructions

The two ORDER tuples now select one registration statement each in `bin/land_v55/core/{queue,recheck}/bindings.py`. The unchanged W8f loader still executes those statements. They call `dan.program.land_queue.install` with the entry dictionary and the corresponding QUEUE or RECHECK mapping. W8f can install both mappings together with `land_queue.install(globals(), land_queue.QUEUE | land_queue.RECHECK)` after supplying `HERE` and `_land_ports`, then delete both registration directories when retiring the core loader. No implementation remains in the old directories.

The program supplies required keyword-only arguments at invocation, including names installed later in the entry. Pure functions, classes and constants keep their identities. For functions that need services, the program binds the extra keywords and preserves the public argument list. The program test checks all 122 identities through `inspect.unwrap` and resolves each required dependency against the actual entry. The existing Team object still supplies record, log and notification operations. The program supplies the session and Git environment, the zone planning ports, the hook’s package-folder lookup, the legacy Git failure type and Time Machine exclusion. Logic never receives the entry dictionary.

## Source and name inventory

Left paths start at `bin/land_v55/core/`. Right modules start at `dan.landing.` under `lib/dan/landing/`. Each listed name retains its spelling in land. The binding column identifies the functions whose additional dependencies the program supplies. All other symbols resolve directly.

| Former path | Module | Names | Bound functions |
| --- | --- | --- | --- |
| `queue/entries.py` | `queue.entries` | `entries` | `entries` |
| `queue/queue_priorities.py` | `queue.entries` | `queue_priorities` | `queue_priorities` |
| `queue/entry_current.py` | `queue.entries` | `entry_current` | — |
| `queue/set_aside_entry.py` | `queue.entries` | `set_aside_entry` | `set_aside_entry` |
| `queue/prune_entry.py` | `queue.entries` | `prune_entry` | `prune_entry` |
| `queue/prune_queue.py` | `queue.entries` | `prune_queue` | `prune_queue` |
| `queue/entry_path.py` | `queue.entries` | `entry_path` | `entry_path` |
| `queue/check_work_order.py` | `queue.changes` | `check_work_order`, `_package_lane` | `check_work_order` |
| `queue/stamp_cut_paths.py` | `queue.walls` | `stamp_cut_paths` | `stamp_cut_paths` |
| `queue/outside_walls.py` | `queue.walls` | `outside_walls`, `_inside_walls`, `_in_code_package` | `outside_walls`, `_inside_walls`, `_in_code_package` |
| `queue/crossing_files.py` | `queue.walls` | `crossing_files` | — |
| `queue/jin_receipts_passing.py` | `queue.walls` | `jin_receipts_passing` | `jin_receipts_passing` |
| `queue/g1_outside_walls.py` | `queue.walls` | `g1_outside_walls` | `g1_outside_walls` |
| `queue/declares_doc_level.py` | `queue.changes` | `declares_doc_level` | `declares_doc_level` |
| `queue/work_order_files.py` | `queue.changes` | `work_order_files` | `work_order_files` |
| `queue/lane_test_key.py` | `queue.units` | `lane_test_key` | — |
| `queue/lane_owns_join.py` | `queue.units` | `lane_owns_join` | `lane_owns_join` |
| `queue/unit_step_keys.py` | `queue.units` | `unit_step_keys` | `unit_step_keys` |
| `queue/unit_folders.py` | `queue.units` | `unit_folders` | `unit_folders` |
| `queue/unit_plan.py` | `queue.units` | `unit_plan` | `unit_plan` |
| `queue/root_run_step.py` | `queue.units` | `root_run_step` | `root_run_step` |
| `queue/unit_record_steps.py` | `queue.units` | `unit_record_steps` | `unit_record_steps` |
| `queue/commit_record.py` | `queue.units` | `commit_record` | `commit_record` |
| `queue/current_units.py` | `queue.units` | `current_units` | `current_units` |
| `queue/def_test_units.py` | `queue.steps` | `test_units` | `test_units` |
| `queue/stage2_record.py` | `queue.timing` | `stage2_record` | — |
| `queue/queue_fields.py` | `queue.timing` | `queue_fields` | — |
| `queue/slow_tests_limit_s.py` | `queue.timing` | `SLOW_TESTS_LIMIT_S` | — |
| `queue/step_run_seconds.py` | `queue.timing` | `step_run_seconds` | — |
| `queue/zone_test_prefixes.py` | `queue.timing` | `ZONE_TEST_PREFIXES` | — |
| `queue/is_test_step.py` | `queue.timing` | `is_test_step` | — |
| `queue/step_owner.py` | `queue.followups` | `step_owner` | `step_owner` |
| `queue/slow_tests_flag.py` | `queue.timing` | `slow_tests_flag` | — |
| `queue/slow_tests_path.py` | `queue.followups` | `slow_tests_path` | — |
| `queue/load_slow_tests.py` | `queue.followups` | `load_slow_tests` | `load_slow_tests` |
| `queue/zone_session.py` | `queue.followups` | `zone_session` | — |
| `queue/designer_session.py` | `queue.followups` | `designer_session` | — |
| `queue/followup_zone.py` | `queue.followups` | `followup_zone` | `followup_zone` |
| `queue/open_slow_followup.py` | `queue.followups` | `open_slow_followup` | `open_slow_followup` |
| `queue/slowest_steps.py` | `queue.timing` | `slowest_steps` | — |
| `queue/slow_followup_request.py` | `queue.followups` | `slow_followup_request` | `slow_followup_request` |
| `queue/slow_tests_note.py` | `queue.timing` | `slow_tests_note` | — |
| `queue/report_slow_tests.py` | `queue.followups` | `report_slow_tests` | `report_slow_tests` |
| `queue/close_slow_followups.py` | `queue.followups` | `close_slow_followups` | `close_slow_followups` |
| `queue/stop_notices.py` | `queue.steps` | `STOP_NOTICES` | — |
| `queue/stage2_steps.py` | `queue.steps` | `stage2_steps` | `stage2_steps` |
| `queue/lock_tables.py` | `queue.restore` | `LOCK_MANIFESTS`, `LOCK_INPUTS` | — |
| `queue/lock_inputs.py` | `queue.restore` | `lock_inputs` | — |
| `queue/made_stale.py` | `queue.restore` | `made_stale` | `made_stale` |
| `queue/changed_tracked.py` | `queue.restore` | `changed_tracked` | `changed_tracked` |
| `queue/restore_build_changes.py` | `queue.restore` | `restore_build_changes` | `restore_build_changes` |
| `queue/merge_failure.py` | `queue.merge` | `merge_failure` | `merge_failure` |
| `queue/make_has_check.py` | `queue.plan` | `make_has_check` | — |
| `queue/has_zone_check.py` | `queue.plan` | `has_zone_check` | — |
| `queue/zone_check_steps.py` | `queue.plan` | `zone_check_steps` | — |
| `queue/compile_steps.py` | `queue.plan` | `compile_steps` | `compile_steps` |
| `queue/repo_test_steps.py` | `queue.plan` | `repo_test_steps` | `repo_test_steps` |
| `queue/repo_integration_steps.py` | `queue.plan` | `repo_integration_steps` | `repo_integration_steps` |
| `queue/check_integration.py` | `queue.steps` | `check_integration` | `check_integration` |
| `queue/queue_notices.py` | `queue.members` | `queue_notices` | `queue_notices` |
| `queue/put_back_set_merge.py` | `queue.merge` | `put_back_set_merge` | `put_back_set_merge` |
| `queue/checked_members.py` | `queue.members` | `_refuse_unlandable_set`, `_prove_units`, `checked_members` | `_refuse_unlandable_set`, `_prove_units`, `checked_members` |
| `queue/merge_checked_base.py` | `queue.merge` | `merge_checked_base` | `merge_checked_base` |
| `queue/merge_set_tips.py` | `queue.merge` | `merge_set_tips` | `merge_set_tips` |
| `queue/prove_set_units.py` | `queue.merge` | `prove_set_units` | `prove_set_units` |
| `queue/check_combined_members.py` | `queue.merge` | `check_combined_members` | `check_combined_members` |
| `queue/cmd_land.py` | `queue.submit` | `cmd_land`, `_exit_on_term` | `cmd_land` |
| `queue/stamp_members.py` | `queue.members` | `stamp_members` | `stamp_members` |
| `queue/check_and_queue.py` | `queue.submit` | `check_and_queue` | `check_and_queue` |
| `queue/stage2_entry.py` | `queue.members` | `stage2_entry` | `stage2_entry` |
| `queue/owe_member_moves.py` | `queue.members` | `owe_member_moves` | `owe_member_moves` |
| `queue/entry_waits.py` | `queue.display` | `entry_waits`, `_waits`, `_pending_review` | `entry_waits`, `_pending_review` |
| `queue/queue_rows.py` | `queue.display` | `queue_rows` | `queue_rows` |
| `queue/waiting_rows.py` | `queue.display` | `waiting_rows` | — |
| `queue/cmd_queue.py` | `queue.display` | `cmd_queue` | `cmd_queue` |
| `queue/cmd_land_hold.py` | `queue.commands` | `cmd_land_hold`, `_land_hold_because` | `cmd_land_hold`, `_land_hold_because` |
| `queue/cmd_land_cancel.py` | `queue.commands` | `cmd_land_cancel` | `cmd_land_cancel` |
| `queue/cmd_wo_retire.py` | `queue.commands` | `cmd_wo_retire` | `cmd_wo_retire` |
| `queue/cmd_land_next.py` | `queue.commands` | `cmd_land_next` | `cmd_land_next` |
| `recheck/pending_recheck.py` | `recheck.journal` | `pending_recheck` | — |
| `recheck/read_recheck.py` | `recheck.journal` | `read_recheck` | `read_recheck` |
| `recheck/_mark_recheck_done_unlocked.py` | `recheck.journal` | `_mark_recheck_done_unlocked` | `_mark_recheck_done_unlocked` |
| `recheck/mark_recheck_done.py` | `recheck.journal` | `mark_recheck_done` | `mark_recheck_done` |
| `recheck/checkout_failed.py` | `recheck.results` | `CheckoutFailed` | — |
| `recheck/itest_checkout.py` | `recheck.results` | `itest_checkout` | `itest_checkout` |
| `recheck/recheck_steps.py` | `recheck.results` | `recheck_steps` | `recheck_steps` |
| `recheck/integration_result.py` | `recheck.results` | `integration_result` | — |
| `recheck/keep_recheck_logs.py` | `recheck.results` | `RECHECK_LOGS_KEPT`, `keep_recheck_logs` | `keep_recheck_logs` |
| `recheck/recheck_findings.py` | `recheck.findings` | `recheck_findings` | — |
| `recheck/landing_fix_note.py` | `recheck.findings` | `landing_fix_note` | — |
| `recheck/open_recheck_finding.py` | `recheck.findings` | `open_recheck_finding` | `open_recheck_finding` |
| `recheck/apply_recheck_findings.py` | `recheck.findings` | `apply_recheck_findings`, `_batches_passing`, `_batch_refusals` | `apply_recheck_findings` |
| `recheck/complete_recheck.py` | `recheck.journal` | `complete_recheck` | `complete_recheck` |
| `recheck/recheck_checkout_notice.py` | `recheck.journal` | `recheck_checkout_notice` | `recheck_checkout_notice` |
| `recheck/recheck_result.py` | `recheck.results` | `recheck_result` | `recheck_result` |
| `recheck/compile_step_owner.py` | `recheck.findings` | `compile_step_owner` | `compile_step_owner` |
| `recheck/recheck_one.py` | `recheck.runner` | `recheck_one` | `recheck_one` |
| `recheck/run_recheck_tick.py` | `recheck.runner` | `run_recheck_tick` | `run_recheck_tick` |
| `recheck/recheck_ready.py` | `recheck.runner` | `recheck_ready` | `recheck_ready` |
| `recheck/cmd_recheck_run.py` | `recheck.runner` | `cmd_recheck_run` | `cmd_recheck_run` |
| `recheck/sweep_cache_shells.py` | `recheck.advance` | `sweep_cache_shells` | `sweep_cache_shells` |
| `recheck/queue_maintenance.py` | `recheck.advance` | `queue_maintenance` | `queue_maintenance` |
| `recheck/advance_queue.py` | `recheck.advance` | `advance_queue` | `advance_queue` |
| `recheck/queue_idle_poll.py` | `recheck.advance` | `queue_idle_poll` | `queue_idle_poll` |
| `recheck/cmd_queue_run.py` | `recheck.advance` | `cmd_queue_run` | `cmd_queue_run` |
| `recheck/cmd_land_one.py` | `recheck.commands` | `cmd_land_one` | `cmd_land_one` |
| `recheck/revert_args.py` | `recheck.commands` | `revert_args` | — |
| `recheck/cmd_revert.py` | `recheck.commands` | `cmd_revert` | `cmd_revert` |
| `recheck/argparse_ns.py` | `recheck.commands` | `argparse_ns` | — |

## Readers outside the move

These are static references in the base checkout from the entry, sibling fragments and share modules. Each line identifies a bare core or entry name, or a direct attribute on host or land. Computed lookups and command dispatch may use additional names. The resolution test covers the full definition inventory regardless of visible callers. A separate name search found no direct reference in `bin/codeteam`.

| Base reader | Name and line |
| --- | --- |
| `bin/land_v55/check_fix_ids.py` | `load_slow_tests` 12, `slow_tests_path` 13 |
| `bin/land_v55/check_slot_command.py` | `has_zone_check` 15, `make_has_check` 15 |
| `bin/land_v55/check_slot_steps.py` | `zone_check_steps` 13 |
| `bin/land_v55/close_fixes.py` | `close_slow_followups` 51, `load_slow_tests` 52 |
| `bin/land_v55/cmd_folder_remove.py` | `entry_path` 31 |
| `bin/land_v55/cmd_keep_sync.py` | `argparse_ns` 49 |
| `bin/land_v55/cmd_squash.py` | `load_slow_tests` 82, `slow_tests_path` 85 |
| `bin/land_v55/core/docs_pass/commit_stamp.py` | `argparse_ns` 12, `cmd_wo_retire` 12 |
| `bin/land_v55/core/docs_pass/resume_stamp.py` | `argparse_ns` 15, `cmd_wo_retire` 15, `entry_path` 8 |
| `bin/land_v55/core/docs_pass/write_stamp_commit.py` | `argparse_ns` 27, `cmd_wo_retire` 27 |
| `bin/land_v55/core/landing/zone_tests.py` | `lane_test_key` 22 |
| `bin/land_v55/core/main/main.py` | `cmd_land` 149, `cmd_land_cancel` 157, `cmd_land_hold` 150, `cmd_land_next` 150, `cmd_land_one` 150, `cmd_queue` 149, `cmd_queue_run` 150, `cmd_recheck_run` 150, `cmd_revert` 165, `cmd_wo_retire` 157 |
| `bin/land_v55/core/review/cleanup_landing.py` | `zone_session` 5 |
| `bin/land_v55/core/review/cmd_finding_drop.py` | `load_slow_tests` 9, `slow_tests_path` 11, 12 |
| `bin/land_v55/core/review/cmd_wo_hold.py` | `entry_path` 35 |
| `bin/land_v55/core/review/doc_fix_facts.py` | `outside_walls` 21 |
| `bin/land_v55/core/review/doc_fix_owe_moves.py` | `owe_member_moves` 8 |
| `bin/land_v55/core/review/doc_fix_records.py` | `entry_path` 7 |
| `bin/land_v55/core/review/land_entry.py` | `entry_current` 10, `set_aside_entry` 11, 19, `zone_session` 13 |
| `bin/land_v55/core/review/member_bookkeeping.py` | `close_slow_followups` 17 |
| `bin/land_v55/core/review/release_reviewed_entry.py` | `entry_path` 4 |
| `bin/land_v55/core/review/remove_finished_v54_trees.py` | `cmd_wo_retire` 25, `entry_path` 77 |
| `bin/land_v55/core/review/send_review_back.py` | `entry_path` 4 |
| `bin/land_v55/core/shared/move_tip.py` | `read_recheck` 9 |
| `bin/land_v55/core/validation/apply_validation_findings.py` | `recheck_findings` 5 |
| `bin/land_v55/core/validation/migrate_v54_steps.py` | `argparse_ns` 11, `read_recheck` 22 |
| `bin/land_v55/core/validation/open_validation_finding.py` | `landing_fix_note` 35 |
| `bin/land_v55/core/validation/stage6_target.py` | `read_recheck` 10 |
| `bin/land_v55/core/wo_trees/wo_pull.py` | `merge_failure` 12 |
| `bin/land_v55/g7_commands.py` | `lane_test_key` 91, `repo_integration_steps` 92 |
| `bin/land_v55/g7_slow_tests.py` | `report_slow_tests` 30, `slow_tests_flag` 25 |
| `bin/land_v55/generated_targets.py` | `crossing_files` 28, 29 |
| `bin/land_v55/slow_squash_request.py` | `slowest_steps` 12 |
| `bin/land_v55/zit_slow_tests.py` | `report_slow_tests` 25, `slow_tests_flag` 17, `stage2_record` 38 |
| `bin/land_v55/zone_zit_steps.py` | `root_run_step` 22, `unit_plan` 17 |
| `share/codeteam_batch_fix_finding.py` | `is_test_step` 88, `step_owner` 88, `zone_session` 98 |
| `share/codeteam_batch_send_back.py` | `zone_session` 28 |
| `share/codeteam_land_one.py` | `entry_path` 46, `prune_queue` 45 |
| `share/codeteam_queue_batch.py` | `CheckoutFailed` 116, 118, `is_test_step` 78, `itest_checkout` 115, `keep_recheck_logs` 80, `recheck_steps` 68, `report_slow_tests` 129, `slow_tests_flag` 127, `stage2_record` 35, `step_owner` 128, `step_run_seconds` 78, `zone_session` 89 |
| `share/codeteam_recheck_slow_report.py` | `SLOW_TESTS_LIMIT_S` 31, 45, `report_slow_tests` 22, `slow_tests_note` 32 |

## Dependencies at the merge

The following sites take a name provided outside W8e through the entry. Each location is the definition line in the new module. This includes external values and functions passed as callbacks. The list excludes imports, local helpers and the program-supplied services described above.

| Module and line | Caller | External names |
| --- | --- | --- |
| `queue.changes:4` | `declares_doc_level` | `DOC_LEVEL`, `git`, `out` |
| `queue.changes:15` | `work_order_files` | `changed_files`, `out`, `own_commits`, `review_files` |
| `queue.changes:29` | `check_work_order` | `die`, `out` |
| `queue.commands:7` | `cmd_land_hold` | `die`, `hold_squash`, `now`, `release_squash` |
| `queue.commands:36` | `_land_hold_because` | `die` |
| `queue.commands:41` | `cmd_land_cancel` | `Lock`, `die`, `now` |
| `queue.commands:60` | `cmd_land_next` | `die`, `moved_line` |
| `queue.commands:75` | `cmd_wo_retire` | `die`, `git`, `now`, `out`, `raise_security_findings`, `refuse_request_folder`, `save_record`, `security_findings` |
| `queue.display:8` | `entry_waits` | `hold_stamp` |
| `queue.display:34` | `_pending_review` | `hold_stamp`, `now`, `safe` |
| `queue.display:58` | `queue_rows` | `running_batch_wos` |
| `queue.display:81` | `cmd_queue` | `held_squash_rows` |
| `queue.entries:30` | `queue_priorities` | `all_findings` |
| `queue.entries:49` | `set_aside_entry` | `now` |
| `queue.followups:35` | `step_owner` | `zone_of_file` |
| `queue.followups:42` | `followup_zone` | `in_zone`, `zone_of_file` |
| `queue.followups:59` | `open_slow_followup` | `FindingsLock`, `save_record` |
| `queue.followups:99` | `report_slow_tests` | `now` |
| `queue.followups:126` | `close_slow_followups` | `FindingsLock`, `save_record` |
| `queue.members:11` | `_refuse_unlandable_set` | `die`, `entry_members`, `lane_branch_head`, `lane_entry_moved`, `refuse_request_folder`, `v54_orc_refusal` |
| `queue.members:34` | `_prove_units` | `die`, `out` |
| `queue.members:54` | `checked_members` | `carried_check`, `die`, `no_build_kind`, `open_records` |
| `queue.members:91` | `queue_notices` | `api_delta`, `interface_changes`, `tag_wo` |
| `queue.members:111` | `stamp_members` | `member_label`, `set_label` |
| `queue.members:133` | `owe_member_moves` | `in_scope` |
| `queue.members:142` | `stage2_entry` | `queue_entry` |
| `queue.merge:8` | `merge_failure` | `out` |
| `queue.merge:18` | `put_back_set_merge` | `git`, `out` |
| `queue.merge:48` | `merge_checked_base` | `CONFLICT`, `git`, `out`, `touches_zone` |
| `queue.merge:67` | `merge_set_tips` | `CONFLICT`, `git` |
| `queue.merge:79` | `prove_set_units` | `GATE` |
| `queue.merge:100` | `check_combined_members` | `changed_files`, `git`, `own_base`, `reach` |
| `queue.plan:34` | `compile_steps` | `check_slot_steps`, `default_check`, `run` |
| `queue.plan:53` | `repo_test_steps` | `reaching_tests` |
| `queue.restore:53` | `made_stale` | `changed_files`, `git`, `own_base` |
| `queue.restore:89` | `changed_tracked` | `git` |
| `queue.restore:100` | `restore_build_changes` | `git`, `out` |
| `queue.steps:23` | `stage2_steps` | `no_check_judge`, `run_steps`, `team_env`, `tree_files` |
| `queue.steps:59` | `test_units` | `GATE`, `zone_tests` |
| `queue.steps:70` | `check_integration` | `GATE`, `reach`, `runs_ccjin`, `zone_tests` |
| `queue.submit:8` | `cmd_land` | `NOT_MOVED`, `check_fix_ids`, `die`, `stage_admit`, `term_handlers`, `v54_unmoved` |
| `queue.submit:46` | `check_and_queue` | `Lock`, `changed_files`, `now`, `out`, `own_base`, `queue_stage3`, `stage3_request` |
| `queue.units:17` | `lane_owns_join` | `lane_rec` |
| `queue.units:32` | `unit_folders` | `loose_owned_tests`, `test_folders` |
| `queue.units:45` | `unit_step_keys` | `lane_rec`, `runs_ccjin`, `team_env`, `zone_check_ids` |
| `queue.units:74` | `root_run_step` | `TEST_TEMPLATE` |
| `queue.units:85` | `unit_record_steps` | `lane_rec`, `runs_ccjin`, `zone_tests` |
| `queue.units:111` | `current_units` | `ccjin_units_proven`, `out`, `runs_ccjin`, `units_pass` |
| `queue.walls:10` | `stamp_cut_paths` | `out`, `own_commits`, `tool_made_reason` |
| `queue.walls:23` | `outside_walls` | `guard_walls`, `receipt_path` |
| `queue.walls:44` | `_inside_walls` | `in_zone` |
| `queue.walls:71` | `jin_receipts_passing` | `find_tool`, `git` |
| `queue.walls:101` | `g1_outside_walls` | `guard_walls`, `runs_ccjin` |
| `recheck.advance:10` | `sweep_cache_shells` | `cache_shell`, `generated_cache`, `open_records` |
| `recheck.advance:36` | `queue_maintenance` | `clean_idle`, `features_due_locked`, `finish_ended_folders`, `remove_finished_v54_trees` |
| `recheck.advance:59` | `advance_queue` | `Lock`, `REFUSED`, `entry_members`, `land_entry`, `lane_branch_head`, `lane_hold_moved`, `lane_hold_moved_owed`, `moves_after_lock`, `positions_hold`, `queue_batch`, `retry_gates_open`, `retry_zone_moves` |
| `recheck.advance:107` | `queue_idle_poll` | `halted`, `runner_unmoved` |
| `recheck.advance:115` | `cmd_queue_run` | `drive_buildq_restart`, `line_buffered_stdout`, `runner_restart` |
| `recheck.commands:8` | `cmd_land_one` | `Lock`, `NOT_MOVED`, `die`, `land_one`, `positions_hold`, `refuse_request_folder`, `v54_unmoved` |
| `recheck.commands:26` | `cmd_revert` | `MADE_BY`, `die`, `git`, `out`, `wo_cut_git` |
| `recheck.findings:39` | `open_recheck_finding` | `feature_of`, `load_findings`, `save_findings` |
| `recheck.findings:71` | `apply_recheck_findings` | `FindingsLock`, `all_findings`, `load_findings`, `save_findings`, `update_finding` |
| `recheck.findings:137` | `compile_step_owner` | `fix_forward_owner` |
| `recheck.journal:36` | `mark_recheck_done` | `Lock` |
| `recheck.journal:41` | `recheck_checkout_notice` | `Lock` |
| `recheck.journal:61` | `complete_recheck` | `Lock`, `after_landing`, `landed_rec`, `now` |
| `recheck.results:19` | `itest_checkout` | `git` |
| `recheck.results:38` | `recheck_steps` | `TEST_TEMPLATE`, `ccjin_g7_steps`, `in_scope`, `lane_rec`, `rit_roots`, `runs_ccjin`, `test_folders`, `zone_steps`, `zone_tests` |
| `recheck.results:104` | `recheck_result` | `git`, `no_check_judge`, `now`, `runs_ccjin`, `step_results`, `team_env` |
| `recheck.runner:11` | `recheck_one` | `itest_lock`, `landed_rec`, `now`, `recheck_at`, `recheck_slow_report`, `validation_zone` |
| `recheck.runner:57` | `run_recheck_tick` | `stage_admit` |
| `recheck.runner:70` | `recheck_ready` | `git`, `halted`, `runner_unmoved` |
| `recheck.runner:83` | `cmd_recheck_run` | `line_buffered_stdout`, `runner_restart` |

### Share consumers

Four retained share helpers used to receive a copy of all land globals. The program selects these fields for them at the call boundary. The queue batch selection covers the helpers called by land-one too.

- queue_batch and land_one receive `CONFLICT`, `CheckoutFailed`, `FindingsLock`, `GATE`, `Lock`, `REFUSED`, `all_findings`, `batch_callees`, `batch_tree`, `conflicting_landings`, `die`, `entry_members`, `entry_path`, `failing_test_names`, `feature_of`, `fix_forward_owner`, `integration_send_back`, `is_test_step`, `itest_checkout`, `itest_lock`, `keep_recheck_logs`, `keep_stage2_records`, `land_entry`, `landed_rec`, `landing_conflict`, `lane_branch_head`, `lane_entry_moved`, `load_findings`, `merge_landing_member`, `now`, `out`, `prune_queue`, `queue_batch`, `recheck_at`, `recheck_steps`, `report_slow_tests`, `save_findings`, `slow_tests_flag`, `stage2_record`, `stage_admit`, `step_owner`, `step_results`, `step_run_seconds`, `team_env`, `test_run_s`, `zone_session`.
- moved_line receive `entry_members`, `lane_branch_head`, `lane_entry_moved`.
- recheck_slow_report receive `SLOW_TESTS_LIMIT_S`, `landed_rec`, `now`, `report_slow_tests`, `slow_tests_note`.

## Consolidation and Ting

- Queue display and scheduling use one ordered snapshot reader in `queue.entries.read_entries`. Hold and release share their entry write.
- Member checks reuse the records returned by the initial refusal check. Zone test planning and script exclusions come from `dan.zone.plan`.
- Recheck completion and checkout failure share the atomic journal writer in `recheck.journal._write_rows`. The result append has one site. New findings use the same zone recipient selection as slow follow-ups.
- The supplied December 13 Ting export names these paths only as dependents of candidate 19, the hub in `bin/land_v55/core/shared`. None of its five effect sites is in W8e. The queue and recheck functions now accept those operations by name, including git, out, run and save_record. Closing the provider side belongs to the shared-code worker. No fresh index was built.
- Jin 1.x receipt, coverage and gate decisions remain for the J6 merge. The receipt status process and file operations use the ports.

## Test moves

The former scripts under `tests/unit/` now have ordinary pytest names. The previous direct assertions on commands, output, exit codes, records, routing and lock scope are exercised with explicit collaborators.

- `land-build-restore.py` → `test_land_queue_restore.py`
- `land-carried-orders.py` → `test_land_queue_carried.py`
- `land-merge-docs.py` → `test_land_queue_merge.py`
- `land-slow-tests-request.py` → `test_land_queue_requests.py`
- `land-stage2-group.py` → `test_land_queue_groups.py`
- `land-v55-compile_step_owner.py` → `test_land_queue_compile_owner.py`
- `land-wall-lockfiles.py` → `test_land_queue_walls.py`
- `land-recheck-logs.py` → `test_land_recheck_logs.py`

The commit evidence, checkout, result and findings tests from `land-v52-recheck.py` moved to `test_land_queue_evidence.py`. The display and hold cases from `land-v55-queue-says-why.py` moved to `test_land_queue_display.py` and `test_land_queue_hold.py`. Its three cross-worker cases still verify team filtering against the actual running-stage reader. The integration lock case from `land-recheck-batch.py` moved to `test_land_queue_journal.py` alongside six new cases for polling, contention, journal preservation, failed checkout retries, land-next and pruning. The remaining mixed scripts still exercise other workers’ entry and stage paths. The batch scenarios take their integration-tree lock on fake files. Tests of repo test planning and build timing now import the package. The new program test is `tests/program/test_land_queue_names.py`. No smoke test or golden was changed.

## Verification

All test runs used Homebrew Python 3.15 at the worktree root with an empty `CODETEAM_MANIFEST`. The before column uses [the merged W6 measurements](w6-merge.md#verification). I started each directory once on W8e, with the nested integration directory also selected separately under `CODETEAM_TEST_GROUP=integration`. Contracts name the Python files explicitly. Layer checks overlap unit. Counts are passed / skipped / failed / errors.

- Focused pre-move run — 181 passed, six skipped, 28 subtests passed. Final focused run with the renamed files, added cases and Stage 2 reach script — 196 passed, six skipped, 28 subtests passed. The two files with group skips passed all ten cases with the integration group enabled.
- Throwaway repository checks — 37 passed across `tests/integration/land-{queue-priority,queue-batch,build-restore,recheck-logs,v52-recheck,v52-recheck-runner}.py`.
- Two extra hyphenated scripts outside directory collection failed in publish. The same cases failed on a clean archive of `86fcd2d04`. Both reach `record_g7_tested` and try a real Git lookup. `tests/unit/land-v55-orc.py::test_orc_step_verdict_pass` supplies a MemoryPath. `tests/unit/land-v55-security-held.py::test_publish_landing[change-1]` supplies a nonexistent repo. Neither traceback enters the moved paths.
- Ownership on 4,502 prospective files — zero overlaps and 164 unrelated unowned files, none under `lib/` or `v2/`. All old and new code and test lanes were checked, including the shared log test. Each promise has an existing test node. The allowlist is unchanged.
- Jin retains all 68 checks. The coverage lists for 41 checks changed. The three unit selectors for land, share and the remaining tests account for the renamed files. A path check matched all new Python files to a coverage root and exactly one selector per new unit test. No repository-wide Jin proof was requested or recorded. The CLI contracts use their own disposable projects.
- Ruff’s undefined and unused name checks passed on the changed Python modules and tests. The AST scan found no host, exec, adapter, environment, direct lock, direct clock or subprocess use in the two logic packages. Git’s whitespace check passed.

| Suite | Before | W8e |
| --- | --- | --- |
| tests/program | 144 / 0 / 0 / 0 | 145 / 0 / 0 / 0 |
| tests/runtime | 2820 / 26 / 10 / 19 | 2820 / 26 / 10 / 19 |
| tests/unit | 1341 / 0 / 0 / 0 | 1420 / 0 / 0 / 0 |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 |
| zone/tests | 1322 / 340 / 1 / 0 | 1322 / 340 / 1 / 0 |
| zone/tests/integration with integration group | 7 known failures on main, full count unavailable | 398 / 0 / 16 / 0 |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 |
| tests/buildq_program | 11 / 0 / 0 / 0 | 10 / 0 / 1 / 0 |
| v2/tests | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 |
| lib/dan/contracts/*.py | 329 / 13 / 0 / 0 | 329 / 13 / 0 / 0 |
| layers | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 |

Unit also passed 17 subtests. The full program suite includes the one new resolution case. A 580-second cutoff stopped long runs before ten minutes. The following counts account for interrupted runs by collection position.

- Runtime completed 1,911 of 2,875 nodes before the cutoff. The first 1,882 passes and 29 unsuccessful outcomes came from pytest’s progress records. All 29 node IDs and outcomes match [the W6b list](w6b-share.md#cases-requiring-the-external-environment) for the process and tmux fixtures in `test_v55_owner_gate.py`. The remaining 964 nodes returned 938 passes and 26 skips.
- The default zone run failed only `test_codeteam_disk_free_real.py::test_disk_free_gib_on_worktree`, reporting 0.0 GiB as in W6. Integration-group results overlap the default run. The first 210 nodes returned 198 passes and 12 failures before the cutoff. The next groups returned 83/85, 83/85 and 34/34 passes. The collection lists agreed across runs.
- The integration group reproduced the seven known failures in folder_seed (3), g9_ccjin (2), publish_tells_dependents and tool_check_records_request[paths]. The other nine were the same disk probe and all eight cases of `test_land_v55_folder_widen_ccwuji_real.py`. Running those eight against the unchanged base reproduced all eight failures. The ccwuji folder command reported zero available bytes against its 10 GB minimum.
- V2 had reached 21% without a failure when the run stopped. A unittest subtest can add progress marks. I used a conservative cutoff of 449 cases and verified that the resumed node lists cover cases 450–2,141 in order. The first 449 had 139 skips and 310 passes. The three groups returned 168/83, 531/19 and 891/0 passes/skips. Their 1,714 passed subtests exclude the interrupted prefix, for which no final subtest count was printed.
- The build queue program suite’s only failure was `test_slot_startup.py::test_import_time`. The median import time was 319,048 µs against 287,897 µs for the reference. An isolated retry measured 198,846 µs against 194,821 µs. An isolated baseline run passed. The slot entry and client are byte-identical to the baseline. The imports checked by the test passed and its timing assertion is unchanged. A final isolated run after all other W8e suites finished passed in 17.03 seconds. The table retains the full-run result.
- Contracts completed 19 cases before the first cutoff. The smaller group starting at the real Jin batch contract reached its cutoff as well. The single case `lib/dan/contracts/ccjin.py::test_batches[ccjin]` passed in 427.65 seconds. The other 322 nodes returned 309 passes and 13 skips. The collected IDs and the recorded finished IDs match.
