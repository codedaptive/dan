# W8f landing and entry binding

Worktree `dan-w8f` started at `86fcd2d042`, tree `d79c88eaee8da6b7484e83c05888e9489d259901`, also main `7334618077`. No merge or commit was made.

## Entry contract

Before moving the files I loaded main’s tree with Python 3.15’s `SourceFileLoader`, `module_from_spec` and `exec_module` and recorded every key of `vars(entry)` by `callable(value)`. [land_namespace.json](../../tests/program/land_namespace.json) lists 996 callables and 128 other attributes, including private and interpreter names. [test_land_namespace.py](../../tests/program/test_land_namespace.py) checks all 1,124 on two independent entry loads and verifies isolated team classes and merge-base sets. The optional SSH probe’s `_sock` was absent on that baseline load. The entry still sets it when the probe returns.

- `bin/codeteam-land` constructs `LandingPorts`, prepares the program dependencies and calls `dan.landing.main.cli.main`. The command reference moved to `main/usage.py` and remains the entry docstring. Direct share imports stay visible to the restart scanner.
- `bin/land_v55/core/__init__.py` imports the jobs below and injects the current invocation with `partial` where indicated. Its four remaining exec sections are queue, review, recheck and validation in that order. All twelve former section order lists were deleted.
- `bin/land_v55/namespace_host.py` → `bin/land_v55/__init__.py`. The per-load namespace view belongs only to the existing FILES binder. It still loads the other workers’ functions and CONSTANTS as fresh modules. No packaged job reads this view.
- `shared/bind_v55.py` → entry loader (`_spec`, `_land_v55`) and core `load`. `shared/own_ssh.py` → core `_configure_ssh` (`OWN`, `_ssh`, conditional `_sock`). `shared/path_env.py` → core `load` applies `tool_path`. `shared/zone_tool.py` → entry import of `dan.program.zone.land_zone` as `zone_tool`.
- `Team` is built once per load by `shared.records.team_type`. Session readers are `check_manifests/main.py:13`, `plan_check.py:46` and `plan_walls.py:23`. The entry still supplies `codeteam_jj` from the workflow constructor. Session’s `append_findings` and `g1_outside_walls` remain bound by their existing owners.
- `MERGED_BASES`, `CG` and `CCTING` come from the current ports. The import aliases `_bump`, `_version`, `_set_front`, `_squash` and `_line_end` name `bump_version`, `document_version`, `set_front_matter`, `squash_spaces` and `line_end`. `codeteam_step_timing`, `runner_labels`, `services` and `path_matches` still refer to their W6 modules or functions.

## File and name inventory

The 154 source files and 12 order lists came from `bin/land_v55/core/`. Stems below have the destination’s subfolder unless explicitly qualified. Destinations are relative to `lib/dan/landing/`. The program routes above cover four setup files and the special cases in the third column. The last column lists the 117 jobs whose original signatures are restored by binding the first argument.

| Old stems | Destination | Direct names and special cases | Port-bound names |
| --- | --- | --- | --- |
| `doc_level`, `docs_constants`, `front_matter`, `levels`, `missing_file_refs` | `docs_pass/versions.py` | `DOC_LEVEL`, `EXTERNAL_MARK`, `FILE_REF`, `FRONT_VERSION`, `LEVELS`, `_bump`, `_set_front`, `_version`, `missing_file_refs` | — |
| `docs_pass`, `guard_walls`, `judged_docs`, `stated_levels`, `tell_dependents`, `zone_docs` | `docs_pass/assessment.py` | — | `docs_pass`, `guard_walls`, `judged_docs`, `stated_levels`, `tell_dependents`, `zone_docs` |
| `changelog_path`, `section_heads`, `stamp_entry`, `take_changelog_section`, `write_stamp_changelogs`, `write_stamp_documents` | `docs_pass/changelogs.py` | `changelog_path`, `section_heads`, `take_changelog_section` | `stamp_entry`, `write_stamp_changelogs`, `write_stamp_documents` |
| `align_doc_targets`, `document_targets`, `stamp_failed`, `stamp_levels`, `stamp_sources`, `stamp_step_output` | `docs_pass/targets.py` | `StampFailed`, `stamp_levels`, `stamp_step_output` | `align_doc_targets`, `document_targets`, `stamp_sources` |
| `collect_stamps`, `landed_stamps`, `owe_stamps`, `published_stamps`, `stamp_owed`, `stated_stamp`, `stated_stamp_docs`, `unpromoted_stamp` | `docs_pass/pending.py` | `stamp_owed` | `collect_stamps`, `landed_stamps`, `owe_stamps`, `published_stamps`, `stated_stamp`, `stated_stamp_docs`, `unpromoted_stamp` |
| `commit_stamp`, `resume_stamp`, `settle_stamp`, `stamp_docs`, `write_stamp_commit` | `docs_pass/promotion.py` | — | `commit_stamp`, `resume_stamp`, `settle_stamp`, `stamp_docs`, `write_stamp_commit` |
| `owed_published`, `published_doc_rows`, `stamp_in_landing`, `write_publish_stamp` | `docs_pass/publication.py` | `_COVERS_KEY` | `_changed`, `_commit`, `_land_merges`, `_put_back`, `_stage`, `_stamped_on`, `owed_published`, `published_doc_rows`, `stamp_in_landing`, `write_publish_stamp` |
| `member_label`, `moves_label`, `no_build_label`, `set_label` | `comment_only/labels.py` | `member_label`, `moves_label`, `no_build_label`, `set_label` | — |
| `_line_end`, `_squash` | `comment_only/scan.py` | `_line_end`, `_squash` | — |
| `code_text`, `comment_rules`, `python_code`, `toml_code` | `comment_only/lexers.py` | `COMMENT_RULES`, `PY_CODING`, `PY_DIRECTIVE`, `code_text`, `python_code`, `toml_code` | — |
| `c_family_code` | `comment_only/c_family.py` | `C_DIRECTIVE`, `DOC_CODE`, `LINE_DOC`, `RUST_CHAR`, `RUST_RAW`, `SWIFT_OPEN`, `_block_doc`, `_block_end`, `_line_doc`, `_rust_string`, `_swift_interpolation`, `_swift_string`, `c_family_code` | — |
| `comment_only`, `diff_code_files`, `diff_test_moves`, `moves_kind`, `no_build_kind` | `comment_only/changes.py` | `_hunk_lines` | `_blob`, `_comment_change`, `comment_only`, `diff_code_files`, `diff_test_moves`, `moves_kind`, `no_build_kind` |
| `entry_members`, `hang_settings`, `landing_message`, `merge_chain`, `overlapping`, `queue_entry`, `recheck_row`, `units_pass`, `units_to_rerun` | `comment_only/entries.py` | `entry_members`, `hang_settings`, `landing_message`, `merge_chain`, `overlapping`, `queue_entry`, `recheck_row`, `units_pass`, `units_to_rerun` | — |
| `constants`, `die`, `git`, `now`, `out`, `run`, `spawn`, `tool_path` | `shared/commands.py` | `BUILD_OUTPUT_DIRS`, `CONFLICT`, `GATE`, `LAND_TOOL_ENV`, `MADE_BY`, `NOT_MOVED`, `REFUSED`, `SECURITY_HELD_DIR`, `TRAILER`, `WARM_DIRS` | `die`, `git`, `now`, `out`, `run`, `spawn`, `tool_path` |
| `cache_shell`, `clean_dirs`, `generated_cache` | `shared/cache.py` | `_GENERATED_CACHE_DIRS` | `cache_shell`, `clean_dirs`, `generated_cache` |
| `open_records`, `save_record`, `team` | `shared/records.py` | `Team` | `open_records`, `save_record` |
| `file_held_findings`, `hold_security_findings`, `raise_security_findings`, `security_findings` | `shared/findings.py` | `raise_security_findings` | `_file_held_findings_done`, `_file_held_findings_file`, `_hold_security_findings_back_out`, `file_held_findings`, `hold_security_findings`, `security_findings` |
| `move_tip`, `runner_unmoved`, `stage_rows`, `v54_unmoved` | `shared/migration.py` | `stage_rows` | `move_tip`, `runner_unmoved`, `v54_unmoved` |
| `default_check`, `integration_holders`, `lock`, `move_landing`, `prepare`, `team_env` | `landing/workspace.py` | — | `Lock`, `default_check`, `integration_holders`, `move_landing`, `prepare`, `team_env` |
| `queued_seconds`, `records_pass`, `step_lines`, `step_outcome`, `step_patterns`, `stopped_by` | `landing/outcomes.py` | `QUEUED`, `STOPS`, `TESTS_RAN`, `_PASSING`, `queued_seconds`, `step_lines`, `stopped_by` | `records_pass`, `step_outcome` |
| `no_check_judge`, `run_steps`, `step_results`, `stop_steps` | `landing/steps.py` | `codeteam_step_timing` | `no_check_judge`, `run_steps`, `step_results`, `stop_steps` |
| `changed_roots`, `def_test_folder`, `def_test_folders`, `lane_rec` | `landing/roots.py` | `_own_path`, `_skipped`, `lane_rec` | `_kit_crates`, `_owned_roots`, `_reached`, `_with_rust`, `changed_roots`, `test_folder`, `test_folders` |
| `def_test_template`, `zone_tests` | `landing/checks.py` | `TEST_TEMPLATE` | `zone_tests` |
| `link_team_skills`, `root_links`, `warm_clone` | `wo_trees/links.py` | `SKILLS_MARK` | `link_team_skills`, `root_links`, `warm_clone` |
| `clear_stale_branch`, `cmd_wo_cut`, `cut_task`, `cut_zone`, `wo_cut_git` | `wo_trees/cut.py` | — | `_cut_zone_and_partners`, `clear_stale_branch`, `cmd_wo_cut`, `cut_task`, `cut_zone`, `wo_cut_git` |
| `cmd_wo_pull`, `wo_pull` | `wo_trees/pull.py` | — | `cmd_wo_pull`, `wo_pull` |
| `cmd_install_hook`, `guarded_refs`, `install_union_logs`, `product_union_families`, `union_family`, `union_logs` | `hook/attributes.py` | `UNION_END`, `UNION_LOGS`, `UNION_MARK`, `guarded_refs`, `union_family` | `cmd_install_hook`, `install_union_logs`, `product_union_families` |
| `archive_stashes`, `exchange_reverts`, `unpushed`, `v2_layout` | `v2_move/inventory.py` | `REVERT_SUBJECT` | `archive_stashes`, `exchange_reverts`, `unpushed`, `v2_layout` |
| `cmd_migrate` | `v2_move/migrate.py` | — | `cmd_migrate` |
| `plist_path`, `service_jobs`, `service_plist` | `runners/jobs.py` | `runner_labels` | `plist_path`, `service_jobs`, `service_plist` |
| `cmd_service` | `runners/service.py` | `runner_labels`, `services` | `_install_job`, `_job_current`, `_job_status`, `_launchd_print`, `_remove_job`, `_status_label`, `cmd_service` |
| `changed_files`, `comment_only/declared_deps`, `comment_only/in_scope`, `comment_only/zone_of_file`, `docs_only`, `in_zone`, `touches_zone` | `reach/paths.py` | `MERGED_BASES`, `declared_deps`, `docs_only`, `in_scope`, `in_zone`, `path_matches`, `touches_zone`, `zone_of_file` | `changed_files` |
| `comment_only/reach` | `reach/dependencies.py` | — | `reach` |
| `constants`, `declaration_changed`, `interface_changes`, `plus_lines` | `interface_changes/callers.py` | `CCTING`, `CCTING_DB`, `CG`, `DECL_KINDS`, `declaration_changed`, `plus_lines` | `interface_changes` |
| `api_classify`, `api_delta`, `api_range_delta` | `api_delta/declarations.py` | `DECL`, `_decl_pattern`, `_decls`, `_diff_lines`, `api_classify` | `api_delta`, `api_range_delta` |
| `main` | `main/cli.py` | — | `main` |

## Merge dependencies

The entry supplies the following collaborators through `LandingJobs` from the current FILES, core and share bindings. Each location is relative to `lib/dan/landing/`. The remaining Jin 1.x decisions and check IDs keep their current meaning until J6 joins.

| External name | Readers |
| --- | --- |
| `DRAIN_CHECK` | `main/cli.py:156`, `main/cli.py:300` |
| `FINDING_KINDS` | `main/cli.py:117`, `main/cli.py:90` |
| `FindingsLock` | `shared/findings.py:107`, `shared/findings.py:177`, `shared/findings.py:41`, `shared/findings.py:60` |
| `STAMPS_FILE` | `docs_pass/publication.py:144`, `docs_pass/publication.py:20` |
| `alpha_cfg` | `v2_move/migrate.py:68` |
| `alpha_check` | `v2_move/migrate.py:67` |
| `ancestry` | `docs_pass/pending.py:42`, `docs_pass/pending.py:52`, `docs_pass/pending.py:74`, `docs_pass/promotion.py:34` |
| `append_findings` | `shared/findings.py:144` |
| `argparse_ns` | `docs_pass/promotion.py:117`, `docs_pass/promotion.py:73`, `docs_pass/promotion.py:94` |
| `cmd_wo_retire` | `docs_pass/promotion.py:117`, `docs_pass/promotion.py:73`, `docs_pass/promotion.py:94` |
| `contract_consumers` | `reach/dependencies.py:84` |
| `cut_partners` | `wo_trees/cut.py:80` |
| `diff_plus_lines` | `interface_changes/callers.py:82` |
| `entry_path` | `docs_pass/promotion.py:66` |
| `guard_ledger` | `docs_pass/changelogs.py:60`, `docs_pass/targets.py:70` |
| `halted` | `runners/service.py:100` |
| `interface_blast` | `interface_changes/callers.py:74` |
| `landed_rec` | `docs_pass/pending.py:83` |
| `lane_test_key` | `landing/checks.py:34` |
| `merge_failure` | `wo_trees/pull.py:19` |
| `own_base` | `api_delta/declarations.py:102`, `comment_only/changes.py:89`, `interface_changes/callers.py:73` |
| `published_rows` | `docs_pass/publication.py:33` |
| `read_landing_rows` | `docs_pass/pending.py:80` |
| `read_recheck` | `shared/migration.py:37` |
| `record_positions` | `docs_pass/publication.py:202`, `landing/workspace.py:52`, `v2_move/migrate.py:165` |
| `refuse_request_folder` | `wo_trees/pull.py:10` |
| `reland_name` | `v2_move/migrate.py:234` |
| `results` | `v2_move/migrate.py:20`, `v2_move/migrate.py:79`, `v2_move/migrate.py:93`, `v2_move/migrate.py:97` |
| `runs_ccjin` | `landing/checks.py:21` |
| `security_fix_forward` | `shared/findings.py:133` |
| `seed_zones` | `interface_changes/callers.py:98` |
| `serial_results` | `landing/steps.py:67` |
| `source_mtimes` | `wo_trees/links.py:94` |
| `stamp_name` | `docs_pass/promotion.py:26`, `docs_pass/promotion.py:51` |
| `unscoped_reach` | `reach/dependencies.py:95` |
| `warm_itest` | `wo_trees/cut.py:92` |
| `wo_cut_folder` | `wo_trees/cut.py:71` |
| `zone_check_ids` | `landing/checks.py:23` |
| `zone_coordinator` | `v2_move/migrate.py:268` |
| `zone_integration_tests` | `landing/steps.py:104` |

The command map in `bin/land_v55/core/__init__.py::_dispatch` resolves 64 commands for `main/cli.py` on each invocation. Five owned handlers are `cmd_install_hook`, `cmd_migrate`, `cmd_service`, `cmd_wo_cut`, `cmd_wo_pull`. The other handlers are `cmd_accept_positions`, `cmd_alpha_bisect`, `cmd_alpha_install`, `cmd_approve`, `cmd_back_out`, `cmd_backfill_wos`, `cmd_doc_fix`, `cmd_docs_done`, `cmd_docs_land`, `cmd_docs_next`, `cmd_docs_review_count`, `cmd_drain_check`, `cmd_ensure_ccwuji`, `cmd_feature_done`, `cmd_finding`, `cmd_finding_drop`, `cmd_findings`, `cmd_findings_count`, `cmd_first_time`, `cmd_fix_folder`, `cmd_fold`, `cmd_folder_remove`, `cmd_folder_widen`, `cmd_g7_check`, `cmd_g7_run`, `cmd_host_release`, `cmd_host_reserve`, `cmd_join`, `cmd_keep_sync`, `cmd_land`, `cmd_land_cancel`, `cmd_land_change`, `cmd_land_hold`, `cmd_land_next`, `cmd_land_one`, `cmd_land_verdict`, `cmd_layers`, `cmd_migrate_v54`, `cmd_promote`, `cmd_queue`, `cmd_queue_run`, `cmd_recheck_run`, `cmd_revert`, `cmd_reviewed`, `cmd_send_back`, `cmd_sent_back_drop`, `cmd_set`, `cmd_show`, `cmd_squash`, `cmd_squash_withdraw`, `cmd_tool_check`, `cmd_validate_run`, `cmd_validate_suite`, `cmd_wo_hold`, `cmd_wo_retire`, `cmd_wo_tag`, `cmd_would_merge`, `cmd_zit`, `rekind_finding`. The entry also wires `codeteam_tm.build_dirs` and `exclude` for `wo_trees/cut.py`, workflow `commit_files` for `docs_pass/publication.py`, wall loading, tool discovery and the zone interface. `shared/commands.py` supplies the Git environment marker to the migrated jobs.

## Consolidation and Ting

- The two document stamp paths now share `docs_pass.targets.run_after`. Zone membership uses `in_scope` for glob and directory matches. Manifest parsing and landing root defaults use `dan.manifest.reader`.
- Shared record publication uses durable `Files.write_atomic`. Preparation uses the zone lock helper and the landing lock uses the same Files contract. Runner reinstall uses the existing Launchd port. `Files.symlink` and `Proc.read_output` have shared fake and adapter cases in `lib/dan/contracts/files.py` and `proc.py`. The latter preserves strict UTF-8 decoding and universal newlines for merged step output.
- December 13 export index 19 named the old shared hub. All five effect sites moved to Files or Proc, including the SSH probe in the program. Index 28 named runner reinstall, already consolidated with watchdog by W6. Nearby indices 9 and 40 concern sparse matching and queue paths outside this assignment, already shared by W6. No new index was built.

## Test moves

Paths in the first column are relative to `tests/unit/`. The new direct cases use `landing_cases.memory` for effects and call their package modules directly. Mixed legacy tests retain the entry for calls into other workers’ sections.

| Old files or cases | Current location |
| --- | --- |
| `land-changelog-mover.py`, `land-file-refs.py`, `land-tell-dependents.py`, `land-v55-stamp_levels.py` | `test_landing_take_changelog_section.py`, `test_landing_missing_file_refs.py`, `test_landing_dependents.py`, `test_landing_stamp_levels.py` |
| `land-clean-dirs.py`, `land-env.py`, `land-lock-closes.py`, `land-prepare.py`, `land-warm-clone.py` | `test_landing_workspace.py` |
| `land-v55-install-hook.py`, `land-v55-root_links.py`, `land-v55-seat-touches.py` | `test_landing_hook.py`, `test_landing_links.py`, `test_landing_touches_zone.py` |
| `land-zone-plan.py`, root and reach cases from `land-stage2-reach2.py` and `land-v55-zit-passes.py` | `test_landing_roots.py` |
| Scanner and entry cases from `land-comment-only.py` and `land-v52-stages.py` | `test_landing_comments.py` and `test_landing_stages.py` |
| Step execution from `land-removal-units.py`, plus new interruption and boundary tests | `test_landing_jobs.py` |
| `land-v52-service.py` | `tests/program/test_land_service.py` exercises real plist files in an isolated home and supplies launchd callbacks. |
| New main namespace check | `tests/program/test_land_namespace.py` and `tests/program/land_namespace.json` |

## Verification

All runs used Homebrew Python 3.15 from the assigned worktree with an empty `CODETEAM_MANIFEST`. “Before” comes from [W6 merge](w6-merge.md#verification) and the supplied main integration baseline. Only the namespace was captured afresh on the unmodified tree. Counts are passed / skipped / failed / errors. Targeted reruns replace the corresponding earlier results. The two zone rows overlap, as do layers and unit.

| Suite | Before | W8f |
| --- | ---: | ---: |
| tests/program | 144 / 0 / 0 / 0 | 159 / 0 / 0 / 0 |
| tests/runtime | 2820 / 26 / 10 / 19 | 2820 / 26 / 10 / 19 |
| zone/tests | 1322 / 340 / 1 / 0 | 1322 / 340 / 1 / 0 |
| zone/tests/integration with CODETEAM_TEST_GROUP=integration | 7 failures reported | 398 / 0 / 16 / 0 |
| v2/tests | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 |
| tests/unit | 1341 / 0 / 0 / 0 | 1410 / 0 / 0 / 0 across two runs |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 |
| tests/buildq_program | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 |
| lib/dan/contracts/*.py | 329 / 13 / 0 / 0 | 333 / 13 / 0 / 0 |
| tests/unit/test_dan_layers.py | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 |

- No golden changed. `scripts/interface/command_name.py` maps the new parser location back to `codeteam-land`. The old and new parsers yielded the same 195 command items. All 64 command keys and handlers matched in order. The prospective interface check used isolated team and launchd roots and found eight lanes, zero missing items and zero missing documents.
- The ownership check used cached plus untracked, non-ignored paths still present on disk. Of 4,474 paths, 163 were unowned outside lib and v2. Zero overlaps. All new paths have owners. Only the obsolete shared Team TOML note was removed from the layer allowlist. Jin includes the new tests in the land and program checks and excludes the land cases from the residual unit selection.
- The full unit run passed 1,400 cases and 116 subtests. Final collection confirmed 1,410 cases. Ten cases from hyphenated files subsequently moved into pytest discovery, covering zone scope, test roots and interrupted steps. The final focused run passed 179 tests and 114 subtests including all 69 directly discovered landing tests, 67 layer cases, the namespace check and the affected legacy files. A separate restart and runner selection passed 82 cases and 16 subtests. These selections overlap the table.
- The 580-second limit interrupted several suite invocations. For runtime, zone and the integration group, I matched the completed pytest progress symbols to the collected node list and continued from the first unfinished case. For runtime the first 839 results included all 29 non-passing IDs. The IDs and statuses match the owner-gate entries in [W6b](w6b-share.md#cases-requiring-the-external-environment) exactly. The remaining 2,036 ran in smaller groups. The default zone run completed 1,628 cases before the stop and 35 afterward. The lock fixture now patches the imported comment reader’s Git dependency. Both operations passed on rerun. The same disk test as W6 still read 0.0 GiB.
- The integration fixtures for the walls root and the synchronous notification sink now set the dependencies used by the imported jobs. Both security notification cases passed on rerun. The external ccwuji folder setup refused all eight widening cases because its disk probe returned zero bytes, below its 10 GB floor. The focused rerun reproduced all eight refusals before the widening operation.
- The explicit integration group ran 237 cases followed by 177. After fixture corrections, the first segment had 225 passes and 12 failures and the second had 173 passes and four failures. Both promotion restart cases passed once the fixture set the temporary home using `HOME`, which the Files port reads. All seven supplied failures recurred, comprising three folder seed cases, two no-checks G9 cases, the missing integration ref in publish-tells-dependents and the duplicate tool-check record in the paths case. The other nine are the disk probe and eight widening setup refusals described above.
- Additional integration checks exercised notice child completion, the launchd service, interruption, merged bases and caller detection. All 11 pytest cases passed with the fixtures observing notices through the bound spawn job and supplying the launchd callbacks and graph tool. The standalone `land-reach-narrow.py` ran six checks at import and printed PASS for each. Its unconditional exit interrupted pytest collection. I ran the accompanying pytest files separately.
- V2 collected 2,141 cases. In the first 492, the progress counts matched every printed percentage. There were 353 passes and 139 skips. The remaining runs covered cases 493–495 (three passes), 496–1,340 (743 passes and 102 skips) and 1,341–2,141 (801 passes). The interrupted run did not print a subtest total.
- Contracts collected 346 cases. The first 19 passed before the limit. The continuation spent 560 seconds on `lib/dan/contracts/ccjin.py::test_batches[ccjin]`. Cases 21–346 then completed with 313 passes and 13 skips. The isolated real Cjin case passed in 459.23 seconds with a private pytest base directory and `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`. No contract assertions changed for this retry.
- Final checks passed for whitespace, name and signature preservation, ownership, interfaces and layers. The golden file is unchanged and the Git index is empty of staged changes. The four remaining core sections, FILES bindings and Jin 1.x readers are left for their assigned migrations and J6.
