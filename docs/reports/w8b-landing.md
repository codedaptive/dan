# W8b landing review and validation

The input was `dan-w8b` at `86fcd2d04`. This change retires the 105 final FILES modules and the separate constants file. The earlier FILES sections, including the ccjin readers, both entries and W8f’s binder are untouched. The registry in `lib/dan/program/landing_review.py` returns the 122 names below.

## Required W8f join

The unjoined loader still tries to open `published_change.py` and every subsequent file. The branch alone cannot start land. The verification copy differed in one production file, `bin/land_v55/__init__.py`. Its FILES ended immediately before the review-after-publish comment. It removed CONSTANTS and replaced the old constants load at the end of bind with these two lines before returning bound.

```py
    from dan.program.landing_review import review_bindings
    bound.update(review_bindings(namespace))
```

The merged entry can instead update its namespace with the same dictionary after creating `_land_ports` and the workflow. It must provide all the operations listed below by the first action. Every load gets its own dictionary. The core finishes loading after bind, so actions take the entry’s current operations when called. J6 must also remove the old receipt and runs_ccjin dependencies from ReviewOperations when changing the corresponding callers. The registry reads all declared operations for each action. `tests/program/test_land_review_bindings.py` freezes the original function names and constant values independently of the registry and exercises representative calls through the entry. The existing history resolution test now scans landing as well. The program test also checks that the shared docs queue loads afresh and leaves a caller’s module cache intact. A keyword call to append_load_log followed by load_log_rows checks that the registry preserves the entry argument.

## Source moves and entry readers

Each old filename is relative to `bin/land_v55/` and gives the binding name without `.py`. Destinations are relative to `lib/`. Direct functions retain their arguments. Actions receive a leading `LandingPorts` argument from the registry. The last column records static name and namespace reads in the remaining land and session files, relative to `bin/land_v55/` except for the two entries. A dash means no remaining direct read was found there. Calls between moved functions use package imports.

| Old file | New file | Entry resolution | Remaining entry readers |
| --- | --- | --- | --- |
| `published_change.py` | `dan/landing/review/publications.py` | action | — |
| `record_fixes.py` | `dan/landing/review/fixes.py` | action | `cmd_squash.py:54` |
| `carry_fixes.py` | `dan/landing/review/fixes.py` | action | `cmd_fold.py:51`<br>`move_zones_onto.py:116` |
| `close_fixes.py` | `dan/landing/review/closure.py` | action | `close_published_fixes.py:19` |
| `drop_fixes.py` | `dan/landing/review/fixes.py` | action | `cmd_squash_withdraw.py:89,128` |
| `ask_review.py` | `dan/landing/review/publications.py` | action | `publish_landing.py:119` |
| `route_finding.py` | `dan/landing/review/routing.py` | action | — |
| `rekind_finding.py` | `dan/landing/findings/store.py` | action | `core/main/main.py:154` |
| `change_finding.py` | `dan/landing/findings/store.py` | action | `core/review/cmd_finding.py:13` |
| `change_reviewed.py` | `dan/landing/review/publications.py` | action | `core/review/cmd_reviewed.py:7` |
| `change_layer_changes.py` | `dan/landing/review/layers.py` | action | `core/review/cmd_layers.py:14` |
| `manifest_at.py` | `dan/landing/review/layers.py` | action | — |
| `security_fix_forward.py` | `dan/landing/review/routing.py` | action | `core/shared/file_held_findings.py:41` |
| `record_tool_findings.py` | `dan/landing/findings/tools.py` | action | — |
| `fix_batch.py` | `dan/landing/review/batches.py` | action | — |
| `daily_fix_forward.py` | `dan/landing/review/batches.py` | action | `core/review/cmd_finding.py:65` |
| `docs_fix_forward.py` | `dan/landing/review/batches.py` | action | `core/review/cmd_finding.py:62` |
| `spec_doc.py` | `dan/landing/review/routing.py` | direct | `core/review/cmd_finding.py:58` |
| `check_fix_ids.py` | `dan/landing/review/fixes.py` | action | `core/queue/cmd_land.py:28`<br>`core/review/tag_wo.py:9` |
| `cmd_tool_check.py` | `dan/landing/checks/command.py` | action | `core/main/main.py:153` |
| `tool_check.py` | `dan/landing/checks/command.py` | action | `core/review/finish_ended_folders.py:102` |
| `record_tool_check.py` | `dan/landing/checks/record.py` | action | — |
| `append_tool_check.py` | `dan/landing/checks/record.py` | action | `carry_tool_check.py:18` |
| `own_commit_files.py` | `dan/landing/checks/record.py` | action | — |
| `own_diff_hash.py` | `dan/landing/checks/record.py` | action | `carry_tool_check.py:16` |
| `paths_cover_own_diff.py` | `dan/landing/checks/record.py` | action | — |
| `git_stdout.py` | `dan/landing/checks/record.py` | action | `carry_tool_check.py:19,20`<br>`rebase_touch.py:9,12,13` |
| `print_tool_findings.py` | `dan/landing/checks/tools.py` | action | — |
| `cctao_check_run.py` | `dan/landing/checks/tools.py` | action | — |
| `check_command_run.py` | `dan/landing/checks/tools.py` | action | — |
| `tool_check_key.py` | `dan/landing/checks/context.py` | action | — |
| `tool_check_base.py` | `dan/landing/checks/context.py` | action | `carry_tool_check.py:16` |
| `json_or_none.py` | `dan/buildq/read_json.py` | bind files to `read_json` | `held_zones.py:10`<br>`land_under_zit_lock.py:45,107`<br>`report_moved_zone.py:82`<br>`save_approval.py:42` |
| `report_at_top.py` | `dan/landing/checks/tools.py` | direct | — |
| `findings_key.py` | `dan/landing/findings/listing.py` | action | `core/review/cmd_findings.py:7` |
| `filtered_findings.py` | `dan/landing/findings/listing.py` | direct | `core/review/cmd_findings.py:8` |
| `print_findings.py` | `dan/landing/findings/listing.py` | action | `core/review/cmd_findings.py:14` |
| `finding_line.py` | `dan/landing/findings/listing.py` | direct | — |
| `finding_counts.py` | `dan/landing/findings/counts.py` | direct | — |
| `aware_time.py` | `dan/landing/findings/counts.py` | direct | `cmd_backfill_wos.py:21,47`<br>`core/review/finish_ended_folders.py:27` |
| `cmd_findings_count.py` | `dan/landing/findings/counts.py` | action | `core/main/main.py:151` |
| `v55_refs.py` | `dan/landing/positions/guard.py` | direct | — |
| `current_positions.py` | `dan/landing/positions/guard.py` | action | `retry_gates_open.py:15` |
| `recorded_positions.py` | `dan/landing/positions/guard.py` | action | `cmd_land_change.py:141`<br>`integration_onto_base.py:12`<br>`land_batch.py:62`<br>`land_under_zit_lock.py:106`<br>`publish_batch.py:52`<br>`publish_landing.py:60`<br>`refused_key.py:11`<br>`retry_gates_open.py:15` |
| `record_positions.py` | `dan/landing/positions/guard.py` | action | `cmd_land_change.py:137`<br>`commit_g7_receipts.py:24`<br>`core/docs_pass/stamp_in_landing.py:68`<br>`core/landing/move_landing.py:14`<br>`core/v2_move/cmd_migrate.py:106`<br>`core/validation/finish_promotion.py:13`<br>`core/validation/migrate_v54_steps.py:20`<br>`core/validation/sync_integration.py:15`<br>`integration_onto_base.py:21`<br>`land_batch.py:96,122`<br>`land_under_zit_lock.py:100,105`<br>`publish_batch.py:75`<br>`publish_landing.py:94`<br>`recommit_g7_receipts.py:17`<br>`reset_landing.py:15` |
| `positions_hold.py` | `dan/landing/positions/guard.py` | action | `cmd_land_change.py:59`<br>`core/recheck/advance_queue.py:30`<br>`core/recheck/cmd_land_one.py:10` |
| `cmd_accept_positions.py` | `dan/landing/positions/guard.py` | action | `core/main/main.py:166` |
| `accepted_publications.py` | `dan/landing/positions/accept.py` | action | — |
| `cmd_keep_sync.py` | `dan/landing/positions/sync.py` | action | `core/main/main.py:167` |
| `published_rows.py` | `dan/landing/review/publications.py` | action | `close_published_fixes.py:39`<br>`core/docs_pass/owed_published.py:14`<br>`retry_zone_moves.py:26`<br>`set_published.py:14`<br>`zone_holds_published.py:12` |
| `published_zone.py` | `dan/landing/review/publications.py` | action | `core/validation/open_validation_finding.py:16` |
| `open_validation_tests.py` | `dan/landing/bisect/search.py` | action | — |
| `failing_names.py` | `dan/landing/bisect/probes.py` | direct | — |
| `bisect_probe.py` | `dan/landing/bisect/probes.py` | action | — |
| `bisect_base.py` | `dan/landing/bisect/probes.py` | action | — |
| `bisect_step.py` | `dan/landing/bisect/probes.py` | action | — |
| `bisect_published.py` | `dan/landing/bisect/search.py` | action | — |
| `bisect_blame.py` | `dan/landing/bisect/search.py` | action | `core/validation/validate_one.py:36` |
| `bisect_answer.py` | `dan/landing/bisect/search.py` | direct | — |
| `path_owner.py` | `dan/landing/owners/paths.py` | action | `core/validation/validation_zone.py:20` |
| `specific_owner.py` | `dan/landing/owners/paths.py` | action | `failing_members.py:68` |
| `fix_forward_owner.py` | `dan/landing/owners/paths.py` | action | `core/recheck/compile_step_owner.py:15`<br>`g7_fix_forward.py:22` |
| `path_test_owner.py` | `dan/landing/owners/tests_map.py` | action | `g7_owner_zones.py:37,40` |
| `mapped_test_owner.py` | `dan/landing/owners/tests_map.py` | action | `core/validation/validation_zone.py:17` |
| `is_module_name.py` | `dan/landing/owners/tests_map.py` | direct | `core/validation/validation_zone.py:19` |
| `index_root.py` | `dan/landing/folders/index.py` | action | `failing_test_callees.py:23`<br>`function_ranges.py:15`<br>`g7_owner_zones.py:59`<br>`unowned_failure.py:45,63` |
| `contract_consumers.py` | `dan/landing/owners/paths.py` | direct | `core/comment_only/reach.py:66`<br>`g7_owner_zones.py:31` |
| `seed_folder.py` | `dan/landing/folders/index.py` | action | `ensure_zone_folder.py:72`<br>`integration_folder.py:20` |
| `append_findings.py` | `dan/landing/findings/store.py` | action | `core/shared/file_held_findings.py:51`<br>`g7_fix_forward.py:39`<br>`session/plan_check.py:46` |
| `approval_files.py` | `dan/landing/approval/records.py` | action | `batch_queue.py:43`<br>`cmd_show.py:23`<br>`sent_back_open.py:49`<br>`unapproved_members.py:32,48` |
| `zone_approvals.py` | `dan/landing/approval/records.py` | action | `drop_approval.py:11`<br>`mark_approval_published.py:10`<br>`save_approval.py:23` |
| `approval_record.py` | `dan/landing/approval/records.py` | action | `approved_commit.py:9`<br>`carry_squash_approval.py:14`<br>`check_landing_approval.py:22,49`<br>`cmd_fold.py:42`<br>`rerecord_approval.py:21,33`<br>`save_approval.py:19`<br>`standing_approval.py:15`<br>`unapproved_members.py:27` |
| `unkept_approval.py` | `dan/landing/approval/retention.py` | action | `move_zones_onto.py:64`<br>`recheck_moved_approval.py:17` |
| `kept_approval.py` | `dan/landing/approval/retention.py` | action | `carry_squash_approval.py:17`<br>`check_landing_approval.py:42`<br>`cmd_fold.py:102`<br>`keep_moved_approval.py:15`<br>`rerecord_approval.py:28`<br>`standing_approval.py:24` |
| `without_positions.py` | `dan/landing/approval/retention.py` | direct | — |
| `save_kept_approval.py` | `dan/landing/approval/retention.py` | action | `carry_squash_approval.py:25`<br>`check_landing_approval.py:51`<br>`cmd_fold.py:106`<br>`keep_moved_approval.py:21`<br>`rerecord_approval.py:39` |
| `fix_record.py` | `dan/landing/approval/records.py` | direct | `cmd_approve.py:63`<br>`save_approval.py:20` |
| `widen_request_folder.py` | `dan/landing/folders/widen.py` | action | — |
| `request_folder_target.py` | `dan/landing/folders/widen.py` | action | — |
| `generated_targets.py` | `dan/landing/folders/widen.py` | action | — |
| `cmd_folder_widen.py` | `dan/landing/folders/command.py` | action | `core/main/main.py:158` |
| `stamp_name.py` | `dan/landing/documents/names.py` | action | `core/docs_pass/stamp_docs.py:8,26` |
| `reland_name.py` | `dan/landing/documents/names.py` | action | `core/v2_move/cmd_migrate.py:154` |
| `line_buffered_stdout.py` | `dan/program/landing_review.py` | program function | `core/recheck/cmd_queue_run.py:4`<br>`core/recheck/cmd_recheck_run.py:4`<br>`core/validation/cmd_validate_run.py:7` |
| `load_history.py` | `dan/landing/validation/history.py` | direct | — |
| `changed_since.py` | `dan/landing/validation/history.py` | action | `core/validation/move_live_checkout.py:100`<br>`standing_zit_pass.py:15` |
| `touches_test.py` | `dan/landing/validation/history.py` | action | — |
| `rerun_alone.py` | `dan/landing/validation/reruns.py` | action | — |
| `load_average.py` | `dan/landing/validation/reruns.py` | action | — |
| `load_log_rows.py` | `dan/landing/validation/log.py` | action | — |
| `append_load_log.py` | `dan/landing/validation/log.py` | action | — |
| `load_fix_request.py` | `dan/landing/validation/log.py` | action | — |
| `sort_failures.py` | `dan/landing/validation/reruns.py` | action | `core/validation/validate_one.py:15` |
| `unchanged_since_pass.py` | `dan/landing/validation/history.py` | action | `core/validation/due_validation.py:13`<br>`core/validation/run_validation_tick.py:5` |
| `skip_validation.py` | `dan/landing/validation/log.py` | action | `core/validation/run_validation_tick.py:6` |
| `docs_queue_module.py` | `dan/program/landing_review.py` | program function | — |
| `squash_source.py` | `dan/landing/documents/squash.py` | direct | `squash_wos.py:28` |
| `docs_seat_commit.py` | `dan/landing/documents/queue.py` | action | — |
| `queue_docs_job.py` | `dan/landing/documents/queue.py` | action | `publish_landing.py:102` |
| `docs_hold.py` | `dan/landing/documents/queue.py` | action | — |
| `cmd_docs_next.py` | `dan/landing/documents/queue.py` | action | `core/main/main.py:168` |
| `cmd_docs_done.py` | `dan/landing/documents/queue.py` | action | `core/main/main.py:168` |
| `cmd_docs_review_count.py` | `dan/landing/documents/queue.py` | action | `core/main/main.py:168` |
| `request_squash_ref.py` | `dan/landing/documents/squash.py` | action | `batch_queue.py:56`<br>`zone_squash.py:11`<br>`zone_squash_commit.py:11` |
| `cmd_docs_land.py` | `dan/landing/documents/squash.py` | action | `core/main/main.py:169` |

The single source for all 17 constants moved from `bin/land_v55/land_files.py` to `lib/dan/landing/land_files.py`. The registry takes its uppercase values directly. A relative symlink at the old path preserves W7’s file lookup in `bin/land_v55/session/read_published_rows.py:32–35`. Without it the session reader swallows the missing file and loses published work orders. The two branch-audit publication cases and request-backup sweep exposed this. All 26 cases in the affected files passed in the actual checkout after the link was installed. W7 should take the filename as program input or use a shared data constant when removing the path load. Runtime cannot import the higher landing package. Remove the link with that caller.

| Constant | Remaining entry readers |
| --- | --- |
| `POSITIONS_FILE` | `cmd_land_change.py:141`<br>`integration_onto_base.py:12`<br>`land_batch.py:62`<br>`land_under_zit_lock.py:106`<br>`publish_batch.py:52`<br>`publish_landing.py:60`<br>`refused_key.py:11`<br>`retry_gates_open.py:14` |
| `STOPPED_FILE` | — |
| `LANDING_FILE` | `cmd_back_out.py:21`<br>`cmd_backfill_wos.py:30,31`<br>`cmd_g7_run.py:76,85,98`<br>`cmd_land_change.py:61`<br>`cmd_land_verdict.py:49`<br>`commit_g7_receipts.py:26`<br>`drain_items.py:30`<br>`held_zones.py:10`<br>`land_batch.py:128,130,137`<br>`land_under_zit_lock.py:43`<br>`owe_failures.py:24`<br>`publish_batch.py:90`<br>`publish_landing.py:104`<br>`recommit_g7_receipts.py:19`<br>`record_g7_tested.py:8`<br>`require_seat.py:20`<br>`reset_landing.py:16`<br>`save_approval.py:42`<br>`save_unfinished_members.py:15`<br>`wait_for_verdict.py:21`<br>`waiting_landing.py:9` |
| `PUBLISHED_FILE` | `session/read_published_rows.py:32–35` (path load)<br>`append_published_row.py:7`<br>`cmd_backfill_wos.py:24,34,38` |
| `MOVES_FILE` | `mark_published_moves.py:18`<br>`move_published_zones.py:33`<br>`move_zones_onto.py:55`<br>`retry_zone_moves.py:22` |
| `OWED_FILE` | `off_path_fix_forward.py:16` |
| `STAMPS_FILE` | `core/docs_pass/owed_published.py:8`<br>`core/docs_pass/stamp_in_landing.py:38` |
| `PUBLISHED_MARK` | `backed_off.py:10`<br>`folderless_failures.py:17`<br>`mark_published_moves.py:21`<br>`move_published_zones.py:37`<br>`move_zones_onto.py:72,103,131,145`<br>`save_moves_record.py:24,39`<br>`unmoved_published.py:9` |
| `FIXES_FILE` | `close_published_fixes.py:33` |
| `REVIEWED_FILE` | — |
| `BISECT_FILE` | — |
| `SETS_FILE` | `cmd_set.py:19`<br>`drain_items.py:39`<br>`end_set.py:9`<br>`landing_set.py:11`<br>`publish_landing.py:131`<br>`zone_set.py:11` |
| `HOLDS_FILE` | `release_squash.py:22`<br>`save_hold.py:13`<br>`squash_holds.py:9` |
| `LOAD_FAILURES_FILE` | — |
| `INTEGRATION_FOLDER` | `cmd_g7_run.py:50,72`<br>`crosses_zones.py:12`<br>`integration_folder.py:10,14` |
| `DRAIN_CHECK` | `cmd_drain_check.py:19`<br>`core/main/main.py:78,148,158` |
| `UNFINISHED` | — |

## Other workers’ operations

These are the calls and values supplied by the remaining entry, grouped by caller within `lib/dan/landing/`. The program also takes `_land_ports.files`, `_land_ports.proc` and `codeteam_jj` from the entry. The workflow supplies history methods and its existing Git report operation for `history_git`. The program imports the v2 queue from `bin/land_v55/docs_queue.py`, which is outside FILES. Its public functions handle the queue effects. The program supplies the current session, local load, clock, process diagnostics, output streams, tool lookup and SQLite backup.

| File | Caller | Operations |
| --- | --- | --- |
| `approval/retention.py` | `unkept_approval` | `made_after_approval` |
| `approval/retention.py` | `kept_approval` | `workflow` |
| `approval/retention.py` | `save_kept_approval` | `save_approval` |
| `bisect/probes.py` | `bisect_probe` | `check_at`, `disk_check`, `validation_test_rows` |
| `bisect/probes.py` | `bisect_base` | `now`, `validation_rows` |
| `bisect/probes.py` | `bisect_step` | `now` |
| `bisect/search.py` | `_last_pass` | `stage6_passed`, `validation_rows` |
| `bisect/search.py` | `open_validation_tests` | `all_findings` |
| `checks/command.py` | `_check` | `missing_root_files` |
| `checks/context.py` | `tool_check_key` | `landing_members` |
| `checks/record.py` | `record_tool_check` | `now` |
| `checks/record.py` | `_dirty` | `runs_ccjin`, `uncommitted` |
| `checks/record.py` | `append_tool_check` | `file_lock` |
| `checks/record.py` | `own_commit_files` | `runs_ccjin` |
| `checks/record.py` | `git_stdout` | `git` |
| `checks/tools.py` | `cctao_check_run` | `find_tool` |
| `documents/queue.py` | `docs_seat_commit` | `commit_header`, `history_git` |
| `documents/queue.py` | `queue_docs_job` | `docs_queue` |
| `documents/queue.py` | `docs_hold` | `GATE`, `REFUSED`, `die`, `docs_queue`, `git` |
| `documents/queue.py` | `cmd_docs_next` | `docs_queue` |
| `documents/queue.py` | `cmd_docs_done` | `REFUSED`, `die`, `docs_queue` |
| `documents/squash.py` | `request_squash_ref` | `history_git` |
| `documents/squash.py` | `_request_subjects` | `history_git` |
| `documents/squash.py` | `cmd_docs_land` | `REFUSED`, `commit_header`, `die`, `docs_seat_squash`, `jj_failures`, `require_v55`, `workflow` |
| `findings/counts.py` | `cmd_findings_count` | `all_findings`, `die`, `runs_ccjin`, `sent_back_records` |
| `findings/store.py` | `append_findings` | `FindingsLock`, `load_findings`, `save_findings` |
| `findings/store.py` | `change_finding` | `agree_finding`, `die`, `finding_receipt`, `now` |
| `findings/store.py` | `_check_fields` | `die` |
| `findings/store.py` | `rekind_finding` | `FindingsLock`, `die`, `require_v55` |
| `findings/store.py` | `_rekind` | `die`, `load_findings`, `now`, `save_findings` |
| `findings/tools.py` | `_new_rows` | `now` |
| `folders/command.py` | `cmd_folder_widen` | `die`, `jj_failures` |
| `folders/command.py` | `_check` | `die`, `workflow` |
| `folders/index.py` | `index_root` | `CCTING_DB` |
| `folders/index.py` | `seed_folder` | `CCTING` |
| `folders/widen.py` | `widen_request_folder` | `ccwuji_folder_retry`, `workflow` |
| `folders/widen.py` | `request_folder_target` | `git`, `zone_folder_paths` |
| `folders/widen.py` | `_in_commit` | `workflow` |
| `folders/widen.py` | `generated_targets` | `crossing_files`, `generated_key`, `guard_walls` |
| `folders/widen.py` | `_names` | `git` |
| `owners/paths.py` | `path_owner` | `in_scope` |
| `owners/paths.py` | `specific_owner` | `in_scope` |
| `positions/accept.py` | `accepted_publications` | `close_published_fixes`, `published_row` |
| `positions/accept.py` | `_first_parent_line` | `git` |
| `positions/accept.py` | `_landing` | `commit_header` |
| `positions/guard.py` | `current_positions` | `git` |
| `positions/guard.py` | `record_positions` | `now`, `save_record` |
| `positions/guard.py` | `positions_hold` | `now`, `save_record` |
| `positions/guard.py` | `cmd_accept_positions` | `Lock`, `die`, `now`, `save_record` |
| `positions/sync.py` | `cmd_keep_sync` | `Lock`, `argparse_ns`, `cmd_install_hook`, `die`, `git`, `guarded_refs`, `require_v55` |
| `positions/sync.py` | `_checked_out_in` | `git` |
| `review/batches.py` | `fix_batch` | `FindingsLock` |
| `review/batches.py` | `_is_open` | `load_findings` |
| `review/batches.py` | `daily_fix_forward` | `now`, `zone_coordinator` |
| `review/closure.py` | `close_fixes` | `FindingsLock`, `find_finding`, `now`, `update_finding` |
| `review/closure.py` | `_eligible` | `git` |
| `review/closure.py` | `_close_slow` | `close_slow_followups`, `load_slow_tests`, `now` |
| `review/closure.py` | `_drop_entry` | `FindingsLock`, `save_record` |
| `review/fixes.py` | `record_fixes` | `FindingsLock`, `save_record` |
| `review/fixes.py` | `carry_fixes` | `FindingsLock`, `save_record` |
| `review/fixes.py` | `drop_fixes` | `FindingsLock`, `save_record` |
| `review/fixes.py` | `check_fix_ids` | `die`, `find_finding`, `load_slow_tests`, `slow_tests_path` |
| `review/layers.py` | `change_layer_changes` | `die`, `layer_violations` |
| `review/layers.py` | `manifest_at` | `die`, `git` |
| `review/publications.py` | `published_change` | `die` |
| `review/publications.py` | `ask_review` | `now`, `owners`, `ra`, `runs_ccjin` |
| `review/publications.py` | `change_reviewed` | `die`, `now`, `owners` |
| `review/routing.py` | `route_finding` | `zone_coordinator` |
| `review/routing.py` | `security_fix_forward` | `zone_coordinator` |
| `validation/history.py` | `changed_since` | `git` |
| `validation/history.py` | `touches_test` | `reach`, `reaching_tests`, `validation_zone` |
| `validation/history.py` | `unchanged_since_pass` | `stage6_passed` |
| `validation/log.py` | `load_fix_request` | `validation_zone`, `zone_coordinator` |
| `validation/log.py` | `skip_validation` | `now` |
| `validation/reruns.py` | `rerun_alone` | `check_at` |
| `validation/reruns.py` | `load_average` | `ssh`, `tier_host` |
| `validation/reruns.py` | `sort_failures` | `now`, `validation_rows`, `validation_zone` |
| `validation/reruns.py` | `_load` | `validation_zone` |

## Duplicates and Ting

- No candidate in the December 13 export names one of the 106 assigned production sources. The indices here are zero-based.
- 9 was closed in W6. Generated target selection reads `dan.paths.sparse.in_sparse`. The history workflow still computes uncovered paths.
- 19 names the shared core hub owned by another worker. This slice uses the files, process and clock ports. It retains the entry’s cross-worker commands in the table above.
- 79 and 80 named the two refused-publication tests. Their duplicate `land_change` and `verdict` helpers, and their identical `accept` helper, now live once in `tests/unit/land_review_cases.py`.
- The owner rules share `dan.paths.owners.longest_owners`. Missing or malformed JSON uses `dan.buildq.read_json`. Manifest parsing, test classification, folder kinds, validation log names and file checks use the existing manifest, paths, review and zone rules. Strict JSON line reads and appends share `dan.landing.records`.
- The snapshot adapter and fake run the same committed, missing and corrupt database cases in `lib/dan/contracts/index_backup.py`. The real database stays open in WAL mode during the copy.
- The 38 converted test paths follow `tests/unit/land-v55-<name>.py` → `tests/unit/test_land_review_<name>.py`. `test_land_review_records.py` adds coverage for guarded positions, approval supersession, bisect, documents and index seeding. Mixed tests for commands owned elsewhere retain the entry for those commands.

## Verification

The before column uses the [W6 merge report](w6-merge.md#verification) for the same input tree. Only the 79-file focused comparison was measured on the original checkout in this run. Counts are passed / skipped / failed / errors. The extra integration row selects the integration group and overlaps the default zone directory run.

| Suite | W6 merge | W8b | Where run |
| --- | ---: | ---: | --- |
| tests/program | 144 / 0 / 0 / 0 | 145 / 0 / 0 / 0 | Joined |
| tests/unit | 1341 / 0 / 0 / 0 | 1727 / 0 / 0 / 0 | Joined, plus 17 subtests and two later focused passes |
| tests/runtime | 2820 / 26 / 10 / 19 | 2820 / 26 / 10 / 19 | Joined, split |
| zone/tests | 1322 / 340 / 1 / 0 | 1322 / 340 / 1 / 0 | Joined, split |
| zone/tests/integration | 7 known failures from the assignment | 398 / 0 / 16 / 0 | Joined, integration group, split |
| v2/tests | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 | Joined, split |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 | Joined |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 | Worktree |
| tests/buildq_program | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 | Worktree |
| lib/dan/contracts/*.py | 329 / 13 / 0 / 0 | 341 / 13 / 0 / 0 | Worktree, split |
| Layers | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 | Included in unit and focused runs |

The runner used Homebrew Python 3.15, an empty `CODETEAM_MANIFEST` and the pytest cache disabled. The original worktree supplied the contracts and both build queue runs. Collection of tests/zone reached the old loader through a transitive fixture and stopped on the missing published_change file. Its successful run used the joined copy. The other directory runs used a private copy with the one-file W8f join above. A comparison of all prospective checkout files against the final projection found no other differences apart from this report. The standalone tree still needs the join.

- Focused comparison of 79 explicitly named legacy files, including hyphenated scripts outside default discovery, went from 802 passed and 103 failed to 856 passed and 61 failed. No new failing node IDs appeared. The remaining failures were six in ensure_zone_folder, 16 in publish_batch, five in publish_landing-sets, 26 in publish_landing, one in security-held and seven in seed_folder. The last file’s original graph expectations remain in place. The input implementation already seeded only Ting. The new snapshot cases cover the actual database path and fallback.
- The five direct scripts for the two refused-publication scenarios, review commands, orc and slow fixes passed 4, 7, 8, 31 and 7 cases. The two program resolution tests and 67 layer cases passed together after the final registry changes. An AST comparison matched the parameter names, defaults and variable arguments for all 104 definitions after accounting for the leading ports parameter. The remaining name, json_or_none, binds the files argument of read_json. The full program and unit counts precede two extra unit cases for strict command decoding and a removed worktree. Both additions passed in focused follow-up runs.
- A 165-case focused pass covered fixes, seed behavior, tools, retry, layers and backup. After introducing the typed tool command port to retain the original completed-process object, 137 focused tests passed including the six new tool command contract cases and 67 layer cases. A separate integration selection for tool lookup, command, key and change layers passed 36 and reproduced only `test_tool_check_records_request[paths]`. The change-layer integration fixture now patches the directly imported publication reader. The tool subprocess assertions are unchanged.
- The tool adapter and fake share `lib/dan/contracts/tool_command.py` for working directories, arguments, failure status, both text streams, missing executables and invalid UTF-8. Fix recording and closure now read the same strict, empty-file-aware record through `dan.landing.review.fixes.read_fixes`.
- Jin read all 68 checks. The files and process checks include the two new contract modules. The landing check selects the converted tests and the program check already collects the program directory. The manifest adds the landing logic, program registry, shared test cases and new test paths to land. Existing shared ownership covers ports, adapters, fakes and contracts. The prospective tree has 4,540 paths, zero overlaps and 164 unowned paths, all outside lib and v2. The layer allowlist lost one obsolete manifest note. The final source inspection found no host reads, dynamic execution, direct operating system calls or adapter imports in landing.

- Runtime stopped after 595 seconds. Its progress log contained 1,669 passes, 13 failures and 19 errors. Collection listed 2,875 cases. Retrying the 32 unsuccessful cases with the remaining integration IDs produced 475 passes, 10 failures and 19 errors. The other 702 cases were split by fixture root after a conftest name collision. They passed 68 and 608 cases with 17 and 9 skips, respectively. The 29 unresolved runtime cases are all in `test_v55_owner_gate.py`. Process and tmux probes fail in the sandbox, including denial of socket creation.
- The default zone run stopped after 595 seconds with 1,271 passes, 340 skips and two failures. The remaining 50 validation cases passed. The fixture in `zone/tests/integration/land-v55-landing.py` now patches `guard.current_positions` where the guard reads it. The comment-only lock test then passed. The disk-capacity test reproduced W6’s failure at 0.0 GiB.
- V2 stopped at 595 seconds with 353 passes and 139 skips. Of the 1,649 remaining IDs, the non-deck selection passed 1,452 and skipped 19, and the deck selection passed 95 and skipped 83. This accounts for all 2,141 collected tests. The two follow-ups reported 101 and 1,458 passing subtests respectively. The interrupted run has no subtest summary.
- With `CODETEAM_TEST_GROUP=integration`, the integration directory stopped at 595 seconds with 286 passes and 14 failures. Retrying those failures with the remaining cases in groups of 65 and 63 yielded 50 passes and 15 failures, then 62 passes and one failure. All 414 IDs are accounted for. The seven cases listed in the assignment recurred in folder_seed (three), g9_ccjin (two), publish_tells_dependents (one) and tool_check_records_request[paths] (one). The disk probe read 0.0 GiB. All eight cases in `test_land_v55_folder_widen_ccwuji_real.py` stopped on `ccwuji folder zone` before calling land. Wuji returned 3 because it saw zero free bytes against its 10,000,000,000-byte floor. The first failure also reproduced alone. Those eight cases still need to run on a host where Wuji can read disk capacity.
- The contract run stopped at 595 seconds during `test_batches[ccjin]` after 19 passes. The remaining 334 cases outside that one passed 321 and skipped 13. The isolated Jin case passed in 417.82 seconds. This accounts for all 354 cases, including six per new contract module.
