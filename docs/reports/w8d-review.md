# W8d landing review

Based on `86fcd2d04`, branch `dan-w8d`. No commit or staging. The scope is the review section of the old core loader.

## How to join the entry

Replace the review loader step with `entry.update(bind_review(entry))` from `dan.program.landing_review` while assembling the landing entry. The entry must be the dictionary that receives the remaining sections. The current compatibility step is `bin/land_v55/core/review/__init__.py` → `bindings.py`. W8f can delete both when removing the core loader. No implementation remains in either file. W8d leaves the entry and the central loader unchanged.

The program constructs the grouped `ReviewPorts` from the current bindings on invocation. Late binding keeps the remaining sections available and observes the session selected for that invocation. The files and process ports come from the entry’s `_land_ports`. The program supplies the system clock, environment, cwd, CPU count, timeout type and child command. All three effect ports already have adapter and fake contracts. No new system port, adapter or fake was added. Review code imports its own dependencies directly. Tests that intercepted an internal call now patch its importing module.

## Source moves and all 121 names

The source column is relative to `bin/land_v55/core/review/`. Each destination is an importable module under `lib/`. Two rows for the same file indicate a split. Direct names are assigned unchanged. Bound calls receive keyword-only `ports` from the program. The lock constructor uses the same binding as a command. The independent inventory in `tests/program/test_land_review.py` checks object identity after unwrapping every name in a fresh process.

| Original file | Home | Direct names | Bound names |
| --- | --- | --- | --- |
| `safe.py` | `dan.paths.lane` | `safe` | — |
| `feature_of.py` | `dan.landing.review.records` | `feature_of` | — |
| `feature_path.py` | `dan.landing.review.records` | `feature_path` | — |
| `load_feature.py` | `dan.landing.review.records` | — | `load_feature` |
| `save_feature.py` | `dan.landing.review.records` | — | `save_feature` |
| `review_records.py` | `dan.landing.review.records` | — | `review_records` |
| `read_landing_rows.py` | `dan.landing.review.records` | — | `read_landing_rows` |
| `landed_rec.py` | `dan.landing.review.records` | — | `landed_rec` |
| `set_inner_commits.py` | `dan.landing.review.records` | — | `set_inner_commits` |
| `ra.py` | `dan.landing.review.features` | `ra` | — |
| `owners.py` | `dan.landing.review.features` | `owners` | — |
| `open_tagged.py` | `dan.landing.review.features` | — | `open_tagged` |
| `unreviewed.py` | `dan.landing.review.features` | `unreviewed` | — |
| `features_due_locked.py` | `dan.landing.review.features` | — | `features_due_locked` |
| `features_due.py` | `dan.landing.review.features` | — | `features_due` |
| `notify_owners.py` | `dan.landing.review.features` | `notify_owners` | — |
| `after_landing.py` | `dan.landing.review.features` | — | `after_landing` |
| `cmd_feature_done.py` | `dan.landing.review.features` | — | `cmd_feature_done` |
| `tag_wo.py` | `dan.landing.review.orders` | — | `tag_wo` |
| `cmd_wo_tag.py` | `dan.landing.review.orders` | — | `cmd_wo_tag` |
| `cmd_wo_hold.py` | `dan.landing.review.orders` | — | `cmd_wo_hold`, `_wo_hold_release` |
| `landed_refs.py` | `dan.landing.review.history` | `LANDED_ARCHIVES` | `landed_refs` |
| `own_base.py` | `dan.landing.review.history` | — | `own_base` |
| `review_range.py` | `dan.landing.review.history` | — | `review_range` |
| `partner_tips.py` | `dan.landing.review.history` | `partner_tips` | — |
| `own_commits.py` | `dan.landing.review.history` | — | `_first_parent_commits`, `_clean_auto_merge`, `own_commits` |
| `review_files.py` | `dan.landing.review.history` | — | `review_files` |
| `commit_times.py` | `dan.landing.review.history` | — | `commit_times` |
| `stage3_reviewers.py` | `dan.landing.review.rereview` | `stage3_reviewers` | — |
| `fix_answered.py` | `dan.landing.review.rereview` | — | `fix_answered` |
| `open_holding_findings.py` | `dan.landing.review.rereview` | — | `open_holding_findings` |
| `commits_after_findings.py` | `dan.landing.review.rereview` | — | `commits_after_findings` |
| `reviewer_ranges.py` | `dan.landing.review.rereview` | — | `reviewer_ranges` |
| `tool_made_reason.py` | `dan.landing.review.requests` | — | `tool_made_reason` |
| `stage3_record.py` | `dan.landing.review.requests` | — | `stage3_record` |
| `queue_stage3.py` | `dan.landing.review.requests` | — | `queue_stage3` |
| `stage3_request.py` | `dan.landing.review.requests` | — | `stage3_request` |
| `reviewer_finding.py` | `dan.landing.review.verdicts` | `reviewer_finding` | — |
| `verdict_findings.py` | `dan.landing.review.verdicts` | — | `verdict_findings` |
| `accept_stage3.py` | `dan.landing.review.verdicts` | — | `accept_stage3` |
| `send_review_back.py` | `dan.landing.review.verdicts` | — | `send_review_back` |
| `partner_review_back.py` | `dan.landing.review.verdicts` | — | `partner_review_back` |
| `release_reviewed_entry.py` | `dan.landing.review.verdicts` | — | `release_reviewed_entry` |
| `finish_set_verdict.py` | `dan.landing.review.verdicts` | — | `finish_set_verdict` |
| `stage3_verdict.py` | `dan.landing.review.verdicts` | — | `stage3_verdict` |
| `review_refusal.py` | `dan.landing.review.reviewed` | — | `review_refusal` |
| `recorded_pass.py` | `dan.landing.review.reviewed` | — | `recorded_pass` |
| `guard_reviewed.py` | `dan.landing.review.reviewed` | — | `guard_reviewed` |
| `guard_ledger.py` | `dan.landing.review.verdicts` | — | `guard_ledger` |
| `review_entry_notice.py` | `dan.landing.review.verdicts` | — | `review_entry_notice` |
| `cmd_reviewed.py` | `dan.landing.review.reviewed` | — | `cmd_reviewed` |
| `finding_kinds.py` | `dan.landing.review.findings` | `FINDING_KINDS` | — |
| `findings_path.py` | `dan.landing.review.findings` | `findings_path` | — |
| `findings_lock.py` | `dan.landing.review.findings` | — | `FindingsLock` |
| `load_findings.py` | `dan.landing.review.findings` | — | `load_findings` |
| `save_findings.py` | `dan.landing.review.findings` | — | `save_findings` |
| `find_finding.py` | `dan.landing.review.findings` | — | `find_finding` |
| `update_finding.py` | `dan.landing.review.findings` | — | `update_finding` |
| `all_findings.py` | `dan.landing.review.findings` | — | `all_findings` |
| `agree_finding.py` | `dan.landing.review.findings` | — | `agree_finding` |
| `cmd_findings.py` | `dan.landing.review.findings` | — | `cmd_findings` |
| `cmd_finding_drop.py` | `dan.landing.review.findings` | — | `cmd_finding_drop`, `_withdraw_fix_forward` |
| `finding_work_orders.py` | `dan.landing.review.filing` | — | `finding_work_orders` |
| `backlog_finding.py` | `dan.landing.review.filing` | — | `backlog_finding` |
| `held_for_verdict.py` | `dan.landing.review.filing` | `held_for_verdict` | — |
| `validate_finding.py` | `dan.landing.review.filing` | — | `validate_finding` |
| `notify_finding.py` | `dan.landing.review.filing` | `notify_finding` | — |
| `cmd_finding.py` | `dan.landing.review.filing` | — | `cmd_finding`, `_route_backlog_finding` |
| `doc_fix_records.py` | `dan.landing.review.documents` | — | `doc_fix_records` |
| `doc_fix_move_tip.py` | `dan.landing.review.documents` | `doc_fix_move_tip` | — |
| `doc_fix_owe_moves.py` | `dan.landing.review.documents` | — | `doc_fix_owe_moves` |
| `doc_fix_facts.py` | `dan.landing.review.documents` | — | `doc_fix_facts` |
| `doc_fix_commit.py` | `dan.landing.review.documents` | — | `doc_fix_commit` |
| `cmd_doc_fix.py` | `dan.landing.review.documents` | — | `cmd_doc_fix` |
| `layer_violations.py` | `dan.landing.review.layers` | `SWIFT_PATH_DEP`, `CARGO_PATH_DEP` | `layer_violations` |
| `feature_layer_changes.py` | `dan.landing.review.layers` | — | `feature_layer_changes` |
| `cmd_layers.py` | `dan.landing.review.layers` | — | `cmd_layers` |
| `conflicting_landings.py` | `dan.landing.review.conflicts` | — | `conflicting_landings` |
| `intervening_landings.py` | `dan.landing.review.conflicts` | — | `intervening_landings` |
| `landing_conflict.py` | `dan.landing.review.conflicts` | `_kinds`, `_steps` | `landing_conflict`, `_conflict_text` |
| `merge_landing_member.py` | `dan.landing.review.merge` | — | `merge_landing_member` |
| `landing_recheck.py` | `dan.landing.review.merge` | — | `landing_recheck` |
| `land_entry.py` | `dan.landing.review.merge` | — | `land_entry` |
| `cleanup_landing.py` | `dan.landing.review.bookkeeping` | — | `cleanup_landing` |
| `record_landing_members.py` | `dan.landing.review.bookkeeping` | — | `record_landing_members` |
| `member_bookkeeping.py` | `dan.landing.review.bookkeeping` | — | `member_bookkeeping` |
| `landing_bookkeeping.py` | `dan.landing.review.bookkeeping` | — | `landing_bookkeeping` |
| `git_last_activity.py` | `dan.landing.review.idle` | — | `git_last_activity` |
| `clean_idle.py` | `dan.landing.review.idle` | — | `clean_idle`, `_clean_idle_record`, `_clean_idle_note_not_git`, `_clean_idle_if_idle`, `_clean_idle_zone_folders`, `_clean_idle_make` |
| `finish_ended_folders.py` | `dan.landing.review.ended` | — | `finish_ended_folders`, `_finish_ended_folders_record`, `_finish_ended_folders_finish`, `_finish_ended_folders_own`, `_finish_ended_folders_join` |
| `remove_finished_v54_trees.py` | `dan.landing.review.retire` | — | `remove_finished_v54_trees`, `_remove_finished_v54_trees_record`, `_remove_finished_v54_trees_remove`, `_remove_finished_v54_trees_carried` |
| `cmd_first_time.py` | `dan.landing.review.reports` | — | `cmd_first_time` |
| `tell_bob.py` | `dan.landing.review.reports` | — | `tell_bob` |
| `halted.py` | `dan.landing.review.reports` | — | `halted` |
| `folder_at_once.py` | `dan.program.landing_review` | `_RUN_ALL` | — |
| `folder_at_once.py` | `dan.landing.review.validation` | — | `folder_at_once` |
| `run_with_heartbeat.py` | `dan.landing.review.validation` | — | `run_with_heartbeat` |
| `cmd_validate_suite.py` | `dan.landing.review.validation` | — | `cmd_validate_suite` |

## Calls owned outside review

Each row names the actual lookup sites in `dan.landing.review`. The program resolves each leaf from the existing entry by the same name, grouped in `ports.py` for queue, changes, documents and tree operations. The exceptions are `zit_lock` from `codeteam_jj.zit_lock` and `bin_dir` from `HERE`. This is the merge inventory for replacing the remaining bound calls. Team methods on the supplied team remain on that object.

| Existing name | Review callers |
| --- | --- |
| `CONFLICT` | `conflicts.landing_conflict` |
| `GATE` | `ended._finish_ended_folders_join`, `rereview.commits_after_findings` |
| `HERE` | `findings._withdraw_fix_forward`, `idle._clean_idle_make`, `validation.folder_at_once` |
| `Lock` | `documents.cmd_doc_fix`, `features.cmd_feature_done`, `features.features_due_locked`, `orders.tag_wo`, `reviewed.cmd_reviewed`, `reviewed.guard_reviewed` |
| `MADE_BY` | `requests.tool_made_reason` |
| `MERGED_BASES` | `history.own_base` |
| `REFUSED` | `merge.land_entry` |
| `aware_time` | `ended.finish_ended_folders` |
| `change_finding` | `filing.cmd_finding` |
| `change_layer_changes` | `layers.cmd_layers` |
| `change_reviewed` | `reviewed.cmd_reviewed` |
| `check_fix_ids` | `orders.tag_wo` |
| `clean_dirs` | `idle._clean_idle_make` |
| `close_slow_followups` | `bookkeeping.member_bookkeeping` |
| `cmd_join` | `ended._finish_ended_folders_join` |
| `cmd_wo_retire` | `retire.remove_finished_v54_trees` |
| `code_read_docs` | `documents.doc_fix_facts` |
| `codeteam_jj.zit_lock` | `ended._finish_ended_folders_join`, `idle._clean_idle_zone_folders` |
| `daily_fix_forward` | `filing._route_backlog_finding` |
| `die` | `documents.cmd_doc_fix`, `documents.doc_fix_commit`, `documents.doc_fix_facts`, `documents.doc_fix_records`, `filing.cmd_finding`, `filing.validate_finding`, `findings.agree_finding`, `findings.cmd_finding_drop`, `layers.feature_layer_changes`, `merge.land_entry`, `merge.merge_landing_member`, `orders._wo_hold_release`, `orders.cmd_wo_hold`, `orders.tag_wo`, `rereview.commits_after_findings`, `reviewed.cmd_reviewed`, `reviewed.guard_reviewed` |
| `diff_code_files` | `documents.doc_fix_facts` |
| `diff_test_moves` | `documents.doc_fix_facts` |
| `doc_fix_crew_docs` | `documents.doc_fix_facts` |
| `doc_fix_crew_refusal` | `documents.doc_fix_commit` |
| `docs_fix_forward` | `filing._route_backlog_finding` |
| `docs_pass` | `bookkeeping.member_bookkeeping` |
| `entry_current` | `merge.land_entry` |
| `entry_members` | `bookkeeping.record_landing_members`, `merge.land_entry`, `merge.landing_recheck` |
| `entry_path` | `documents.doc_fix_records`, `orders._wo_hold_release`, `retire._remove_finished_v54_trees_carried`, `verdicts.release_reviewed_entry`, `verdicts.send_review_back` |
| `filtered_findings` | `findings.cmd_findings` |
| `finding_receipt` | `filing.cmd_finding` |
| `findings_key` | `findings.cmd_findings` |
| `git` | `bookkeeping.cleanup_landing`, `bookkeeping.record_landing_members`, `conflicts.intervening_landings`, `documents.cmd_doc_fix`, `documents.doc_fix_commit`, `documents.doc_fix_facts`, `ended._finish_ended_folders_own`, `history._clean_auto_merge`, `history.landed_refs`, `history.own_base`, `idle.git_last_activity`, `layers.layer_violations`, `merge.merge_landing_member`, `retire._remove_finished_v54_trees_carried`, `retire._remove_finished_v54_trees_remove` |
| `integration_holders` | `merge.land_entry` |
| `keep_stage2_records` | `bookkeeping.record_landing_members` |
| `landing_message` | `merge.merge_landing_member` |
| `lane_branch_head` | `bookkeeping.cleanup_landing`, `merge.land_entry` |
| `lane_cleanup_landing` | `bookkeeping.cleanup_landing` |
| `lane_entry_refused` | `merge.land_entry` |
| `lane_hold_moved` | `merge.land_entry` |
| `live_cwd_pid` | `ended._finish_ended_folders_finish` |
| `load_slow_tests` | `findings.cmd_finding_drop` |
| `merge_chain` | `merge.land_entry` |
| `merged_base` | `history.own_base` |
| `merged_landing` | `conflicts.intervening_landings` |
| `move_landing` | `merge.land_entry` |
| `moves_label` | `documents.doc_fix_owe_moves` |
| `now` | `bookkeeping.cleanup_landing`, `bookkeeping.landing_bookkeeping`, `bookkeeping.member_bookkeeping`, `bookkeeping.record_landing_members`, `conflicts.landing_conflict`, `ended._finish_ended_folders_join`, `features.after_landing`, `features.features_due`, `filing.cmd_finding`, `findings.close_named_fixes`, `findings.cmd_finding_drop`, `idle._clean_idle_if_idle`, `idle._clean_idle_note_not_git`, `merge.landing_recheck`, `orders.cmd_wo_hold`, `requests.stage3_record`, `retire._remove_finished_v54_trees_remove`, `reviewed.cmd_reviewed`, `reviewed.guard_reviewed`, `verdicts.accept_stage3`, `verdicts.partner_review_back`, `verdicts.send_review_back`, `verdicts.stage3_verdict` |
| `open_records` | `features.open_tagged` |
| `out` | `conflicts.intervening_landings`, `documents.doc_fix_commit`, `documents.doc_fix_facts`, `history._clean_auto_merge`, `history._first_parent_commits`, `history.commit_times`, `history.own_commits`, `history.review_files`, `history.review_range`, `layers.cmd_layers`, `layers.feature_layer_changes`, `layers.layer_violations`, `merge.land_entry`, `merge.landing_recheck`, `merge.merge_landing_member`, `requests.stage3_record` |
| `outside_walls` | `documents.doc_fix_facts` |
| `overlapping` | `merge.landing_recheck` |
| `owe_member_moves` | `documents.doc_fix_owe_moves` |
| `own_work_tree` | `retire._remove_finished_v54_trees_remove` |
| `print_findings` | `findings.cmd_findings` |
| `raise_security_findings` | `retire._remove_finished_v54_trees_remove` |
| `recheck_row` | `merge.landing_recheck` |
| `remove_request_tree` | `ended._finish_ended_folders_finish` |
| `request_partners` | `ended._finish_ended_folders_record` |
| `retire_request` | `ended._finish_ended_folders_finish` |
| `run_steps` | `validation.run_with_heartbeat` |
| `save_record` | `documents.cmd_doc_fix`, `findings.cmd_finding_drop`, `retire._remove_finished_v54_trees_remove`, `verdicts.partner_review_back`, `verdicts.stage3_verdict` |
| `security_findings` | `retire._remove_finished_v54_trees_remove` |
| `sent_back_open` | `findings.cmd_findings` |
| `set_aside_entry` | `merge.land_entry` |
| `slow_tests_path` | `findings.cmd_finding_drop` |
| `spawn` | `findings._withdraw_fix_forward`, `reports.tell_bob` |
| `spec_doc` | `filing._route_backlog_finding` |
| `step_lines` | `validation.run_with_heartbeat` |
| `team_env` | `validation.cmd_validate_suite` |
| `tool_check` | `ended._finish_ended_folders_join` |
| `try_exclusive` | `ended._finish_ended_folders_join`, `idle._clean_idle_zone_folders` |
| `uncommitted` | `ended._finish_ended_folders_finish`, `retire._remove_finished_v54_trees_remove` |
| `unlanded_commits` | `retire._remove_finished_v54_trees_carried` |
| `v54_orc_refusal` | `merge.land_entry` |
| `zone_session` | `bookkeeping.cleanup_landing`, `merge.land_entry` |

## Duplicates and Ting

- The writer’s `safe` and the deck reader’s `_safe` now share `dan.paths.lane.safe`. The review package uses one review filename constructor, guard lookup, torn or vanished work-order reader and named-fix closer. First-time reporting uses the landed-row reader with a required log. Conflict history keeps its stricter treatment of blank lines.
- December 13 export index 19 is the only production match for the assigned directory. It listed review as a dependent of the shared effect functions. Review now gets file, process and clock effects through ports and receives the existing cross-worker operations above. The shared implementation belongs to the other core worker. J6 and the old ccjin readers were left alone.
- 41 — the old review-specific `make_team` was removed. Review tests use `dan.testing.landing_review.review_case`.
- 55, 56, 57 and 58 — removed the duplicate unit `landed`, `moot_rows`, nested `row` and `team_at`. The fake-disk cases and promotion case use the same serialized set history.
- 60 — the landing and document stamp entry tests share `dan.testing.landing_review.v54_team`.
- 69 — the document-fix fixture and test-move script share `land_runner.files_under`.
- 72 — the two queue integration scripts share `land_runner.queue_git`.
- 51, 52, 68 and 70 concern host reservation, restart, branch sweep and admission fixtures elsewhere in the shared integration conftest. Those functions are outside review and unchanged. Indices refer to the supplied export, without reindexing.

## Test moves

| Before | After |
| --- | --- |
| `tests/unit/land-dropped-findings.py` | `tests/unit/test_landing_review_dropped.py` |
| `tests/unit/land-security-findings.py` | `tests/unit/test_landing_review_holds.py` |
| `tests/unit/land-set-fixes.py` | `tests/unit/test_landing_review_fixes.py` |
| `tests/unit/land-stage3-set.py` | `tests/unit/test_landing_review_requests.py` |
| `tests/unit/land-stage3-security.py` | `tests/unit/test_landing_review_verdicts.py` |
| `tests/unit/land-v55-cmd_layers.py` | `tests/unit/test_landing_review_layers.py` |
| `tests/unit/land-v52-review.py` | `tests/unit/test_landing_review_features.py` |
| Review cases from `tests/unit/land-clean-idle-not-git.py` | `tests/unit/test_landing_review_records.py` |
| Review cases from `tests/unit/land-v55-validation-load-loop.py` | `tests/unit/test_landing_review_validation.py` |
| Review cases from `tests/unit/land-set-boundary.py` | `tests/unit/test_landing_review_sets.py` |

The remaining entry-level cases in mixed scripts still exercise other owners’ commands, such as the v55 findings formatter, promotion and queue admission. Integration fixtures use real throwaway repositories. The direct review tests use the shared fake filesystem, clock and process runner where these effects are needed. The program smoke cases and goldens are unchanged.

## Verification

All runs used the worktree root, Homebrew Python 3.15 and an empty `CODETEAM_MANIFEST`. The directory baselines below come from [W6 merge](w6-merge.md#verification). Focused baselines were measured in this worktree. Counts are passed / skipped / failed / errors. The unit directory run included 48 new pytest cases. Five further tree-cleanup cases were added and checked separately after that run.

| Suite | W6 before | W8d after |
| --- | ---: | ---: |
| tests/program | 144 / 0 / 0 / 0 | 145 / 0 / 0 / 0 |
| tests/runtime | 2820 / 26 / 10 / 19 | 2820 / 26 / 10 / 19 |
| zone/tests | 1322 / 340 / 1 / 0 | 1322 / 340 / 1 / 0 |
| zone/tests/integration, integration group | 7 known failures supplied, no full W6 count | 398 / 0 / 16 / 0 |
| v2/tests | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 |
| tests/unit | 1341 / 0 / 0 / 0 | 1389 / 0 / 0 / 0 |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 |
| tests/buildq_program | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 |
| lib/dan/contracts/*.py | 329 / 13 / 0 / 0 | 329 / 13 / 0 / 0 |
| Layers, also in unit | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 |

- The supplied runtime count of 2,849 is the number of non-skipped cases here. The 29 failure and error IDs exactly match the [W6b owner-gate list](w6b-share.md#runtime). The sandbox denied process lookup and tmux socket creation. The default zone failure is the same real disk probe as W6, which reported 0.0 GiB. V2 passed 2,027 subtests and unit passed 17.
- The explicit legacy unit selection went from 511 passed and 28 failed to 517 passed and 28 failed, with 107 subtests passing on each side. The six additional passes are the former script-only feature tests. All 28 failing IDs matched. They exercise `record_g7_tested` through v55 publication with incomplete Git fixtures in `land-v55-orc.py` (1), `land-v55-publish_landing.py` (26) and `land-v55-security-held.py` (1). This is separate from directory discovery.
- Focused zone integration went from 191 passed and 2 failed to 193 passed and 2 failed. Both g9 ccjin failures matched exactly. The after selection includes two additional cleanup checks.
- The review, feature locking and queue integration batch passed 36 cases. The later document-fix, queue and v54 entry batch passed 39, with three more standalone test-move cases passing. These batches overlap. The direct review, layer, program binding and two promotion checks passed 118 cases together.
- The independent source check matched all 97 original implementation files and every top-level definition against the program test. The validation child program is byte-for-byte identical. Ruff passed on the new review logic, program wiring, test helpers and new pytest files. The layer allowlist and existing golden files are unchanged.
- All new test paths are covered by Jin’s `tests-unit-rest` and `tests-program` checks. Forty existing checks include `lib/dan/landing/`. No check command changed.
- The five additional fake-disk cleanup cases passed alongside record, hold, verdict and layer checks, 88 passed in that narrower run. The final review-only count is 53 cases across 11 files.
- `scripts/owners_check.py` checked the prospective tree using tracked files minus deletions plus nonignored new files. It found 4,511 files, zero owned twice, and 164 unowned outside `lib/` and `v2/`, the same unowned count as W6. All new source and test paths have an owner.

### Integration group

The 590-second cap stopped the initial run after 208 of 414 collected cases. The first 205 cases formed a complete file boundary with 193 passes and 12 failures. The interrupted file and remaining files ran in six smaller batches with 45, 27, 29, 39, 35 and 30 passes respectively, plus four failures. The 12 original failures were also rerun for full diagnostics, with no double counting.

- All seven supplied main failures recurred, three folder seeds, two g9 ccjin cases, publication to a path dependent and the tool-check paths case.
- The same disk probe as the default zone run reported zero free space.
- All eight cases in `test_land_v55_folder_widen_ccwuji_real.py` failed in setup. The installed ccwuji 1.0.1 refused to create a folder with exit 3, reporting zero bytes free against its 10 GB floor. The filesystem reported over 500 GiB free through `df`. To isolate this migration, a separate pytest process served the original 98 review files from `git archive 86fcd2d04` in memory to the entry loader. It read all 98 and reproduced the same eight failing IDs and the same refusal before reaching the command under test. This comparison replaced only the review section, leaving the checkout untouched.

### Contracts

The original command named every Python file directly under `lib/dan/contracts/`. It stopped at the 590-second cap after 19 passes. Of the 342 collected cases, the 315 outside Jin then returned 302 passes and 13 skips. The remaining eight Jin cases reached the cap during the real CLI batching fixture. Seven passed separately. The isolated `test_batches[ccjin]` case passed in 554.57 seconds using a private temporary directory and `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`. No assertion or fixture changed. This accounts for all 342 cases exactly once.
