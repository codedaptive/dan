# W8a · Request folders and landing records

Worktree `dan-w8a` at `86fcd2d0421efb84aa0fa852aeab41fe10bbc4d3`. The first two FILES groups contain 57 folder names ending at `zone_boundary` and seven record names beginning with `ccjin_proven`. The source lists more folder names after `carry_review_fails`. I followed the two complete groups. The third group, entry points, FILES loader, namespace view and core loader are unchanged. No commit or push.

## Program resolution

`bin/land_v55/<name>.py` is the old path in each row. The new path contains the same public name. The old loader still opens each file by path, so each slot contains only imports and, for injected names, a binding assignment. No old slot defines a function. The nine direct imports need no injected ports. For the other 55, `dan.program.landing_folders.bind` supplies a fresh `LandingPorts` from that entry's namespace at invocation, after the remaining sections load. It preserves the public signature and translates wrapped native failures for existing callers. W8f can consume this table directly when the path loader goes away.

The real-entry test `tests/program/test_land_folders.py::test_folder_names` checks all 64 implementation identities and the absence of a public ports argument. A separate AST comparison checked all argument names, defaults and keyword-only arguments against the starting sources.

| Old path | New path | Resolution |
|---|---|---|
| `bin/land_v55/ensure_ccwuji_repo.py` | `lib/dan/landing/folders/setup.py` | ports |
| `bin/land_v55/cmd_ensure_ccwuji.py` | `lib/dan/landing/folders/setup.py` | ports |
| `bin/land_v55/lane_deps.py` | `lib/dan/landing/folders/paths.py` | direct |
| `bin/land_v55/zone_folder_paths.py` | `lib/dan/landing/folders/paths.py` | ports |
| `bin/land_v55/cover_paths.py` | `lib/dan/landing/folders/roots.py` | ports |
| `bin/land_v55/lane_jin_toml.py` | `lib/dan/landing/folders/paths.py` | direct |
| `bin/land_v55/folder_lock_path.py` | `lib/dan/landing/folders/zones.py` | ports |
| `bin/land_v55/ccwuji_folder_retry.py` | `lib/dan/landing/folders/zones.py` | ports |
| `bin/land_v55/ensure_zone_folder.py` | `lib/dan/landing/folders/zones.py` | ports |
| `bin/land_v55/widen_zone_folder.py` | `lib/dan/landing/folders/zones.py` | ports |
| `bin/land_v55/wo_cut_folder.py` | `lib/dan/landing/folders/cut.py` | ports |
| `bin/land_v55/clone_build_output.py` | `lib/dan/landing/folders/cut.py` | ports |
| `bin/land_v55/refuse_request_folder.py` | `lib/dan/landing/folders/guards.py` | ports |
| `bin/land_v55/cmd_folder_remove.py` | `lib/dan/landing/folders/remove.py` | ports |
| `bin/land_v55/save_unsaved_diff.py` | `lib/dan/landing/folders/changes.py` | ports |
| `bin/land_v55/uncommitted.py` | `lib/dan/landing/folders/changes.py` | ports |
| `bin/land_v55/retire_request.py` | `lib/dan/landing/folders/retirement.py` | ports |
| `bin/land_v55/retired_folder_record.py` | `lib/dan/landing/folders/retirement.py` | ports |
| `bin/land_v55/gone_workspace.py` | `lib/dan/landing/folders/retirement.py` | ports |
| `bin/land_v55/retire_gone_workspace.py` | `lib/dan/landing/folders/retirement.py` | ports |
| `bin/land_v55/own_work_tree.py` | `lib/dan/landing/folders/changes.py` | ports |
| `bin/land_v55/live_cwd_pid.py` | `lib/dan/landing/folders/changes.py` | ports |
| `bin/land_v55/remove_request_tree.py` | `lib/dan/landing/folders/remove.py` | ports |
| `bin/land_v55/review_fails.py` | `lib/dan/landing/folders/reviews.py` | ports |
| `bin/land_v55/carry_review_fails.py` | `lib/dan/landing/folders/reviews.py` | ports |
| `bin/land_v55/require_v55.py` | `lib/dan/landing/folders/guards.py` | ports |
| `bin/land_v55/integration_builder.py` | `lib/dan/landing/folders/guards.py` | direct |
| `bin/land_v55/require_seat.py` | `lib/dan/landing/folders/guards.py` | ports |
| `bin/land_v55/jj_failures.py` | `lib/dan/landing/folders/guards.py` | ports |
| `bin/land_v55/existing_zone_folder.py` | `lib/dan/landing/folders/zones.py` | ports |
| `bin/land_v55/cmd_join.py` | `lib/dan/landing/folders/join.py` | ports |
| `bin/land_v55/ccjin_unit_status.py` | `lib/dan/landing/folders/rebase.py` | ports |
| `bin/land_v55/g1_stands.py` | `lib/dan/landing/folders/rebase.py` | ports |
| `bin/land_v55/rebase_touch.py` | `lib/dan/landing/folders/rebase.py` | ports |
| `bin/land_v55/require_tool_check.py` | `lib/dan/landing/folders/checks.py` | ports |
| `bin/land_v55/carry_tool_check.py` | `lib/dan/landing/folders/checks.py` | ports |
| `bin/land_v55/pass_stands.py` | `lib/dan/landing/folders/rebase.py` | ports |
| `bin/land_v55/carry_receipts.py` | `lib/dan/landing/folders/receipts.py` | ports |
| `bin/land_v55/runs_ccjin.py` | `lib/dan/landing/folders/roots.py` | direct |
| `bin/land_v55/cmd_zit.py` | `lib/dan/landing/folders/zit.py` | ports |
| `bin/land_v55/standing_zit_pass.py` | `lib/dan/landing/folders/validation.py` | ports |
| `bin/land_v55/plain_zit_run.py` | `lib/dan/landing/folders/validation.py` | ports |
| `bin/land_v55/ccjin_zit.py` | `lib/dan/landing/folders/ccjin.py` | ports |
| `bin/land_v55/receipt_files.py` | `lib/dan/landing/folders/receipts.py` | ports |
| `bin/land_v55/receipt_path.py` | `lib/dan/landing/folders/receipts.py` | direct |
| `bin/land_v55/receipts_file_set.py` | `lib/dan/landing/folders/receipts.py` | direct |
| `bin/land_v55/replay_receipts.py` | `lib/dan/landing/folders/receipts.py` | ports |
| `bin/land_v55/owned_glob_matches.py` | `lib/dan/landing/folders/paths.py` | direct |
| `bin/land_v55/zit_passes.py` | `lib/dan/landing/folders/validation.py` | ports |
| `bin/land_v55/root_file_paths.py` | `lib/dan/landing/folders/roots.py` | ports |
| `bin/land_v55/missing_root_files.py` | `lib/dan/landing/folders/roots.py` | ports |
| `bin/land_v55/zone_zit_steps.py` | `lib/dan/landing/folders/validation.py` | ports |
| `bin/land_v55/zit_log_lines.py` | `lib/dan/landing/folders/timings.py` | direct |
| `bin/land_v55/zit_slow_tests.py` | `lib/dan/landing/folders/timings.py` | ports |
| `bin/land_v55/slow_squash_request.py` | `lib/dan/landing/folders/timings.py` | ports |
| `bin/land_v55/remove_joined.py` | `lib/dan/landing/folders/cleanup.py` | ports |
| `bin/land_v55/zone_boundary.py` | `lib/dan/landing/folders/join.py` | ports |
| `bin/land_v55/ccjin_proven.py` | `lib/dan/landing/records/evidence.py` | ports |
| `bin/land_v55/integration_proven.py` | `lib/dan/landing/records/evidence.py` | ports |
| `bin/land_v55/add_evidence.py` | `lib/dan/landing/records/evidence.py` | ports |
| `bin/land_v55/record_publish_evidence.py` | `lib/dan/landing/records/evidence.py` | ports |
| `bin/land_v55/wuji_published.py` | `lib/dan/landing/records/evidence.py` | ports |
| `bin/land_v55/ready_to_builder.py` | `lib/dan/landing/records/notices.py` | direct |
| `bin/land_v55/finding_receipt.py` | `lib/dan/landing/records/notices.py` | ports |

## Calls across worker boundaries

The following are the remaining entry names by calling module under `lib/dan/landing/`. Each location is a line in the new module. These dependencies are resolved in `lib/dan/program/landing_folders.py`. Other W8a calls are normal package imports. Wuji and repository operations use the existing workflow, including the Wuji port for status, removal and evidence. The legacy Git text reports still use the entry’s `codeteam_jj._git` through `history_report`. Time Machine operations still use `codeteam_tm.build_dirs` and `codeteam_tm.exclude`. The source timestamp service comes from the entry’s `source_mtimes`. The W7 and W8 binding workers retain those names.

| Calling module | Peer and program dependencies |
|---|---|
| `folders/ccjin.py` | `ccjin_run_args` L73, `find_tool` L44, `fresh_failed_receipts` L51, `lane_rec` L78, `own_check_ids` L84, `own_checks_scope` L72, `team_env` L52 |
| `folders/changes.py` | `git` L69, 81 |
| `folders/checks.py` | `GATE` L28, `append_tool_check` L67, `git` L21, 53, `git_stdout` L68, 69, `now` L69, `own_diff_hash` L65, `tool_check_base` L65 |
| `folders/cut.py` | `codeteam_jj.add_request_folder` L58, `codeteam_jj.widen_folder` L56, `codeteam_tm.build_dirs` L72, `codeteam_tm.exclude` L72, `link_team_skills` L73, `now` L45, `out` L41, `prepare` L71, `root_links` L40, `source_mtimes` L111, `wuji_base` L67, `wuji_partner` L52 |
| `folders/guards.py` | `LANDING_FILE` L45, `die` L16, 21, 50, 60, `zone_coordinator` L44 |
| `folders/join.py` | `CONFLICT` L161, `GATE` L54, 71, 113, 122, `codeteam_jj.join` L84, `codeteam_jj.wuji.status` L130, `codeteam_jj.zit_lock` L67, `die` L33, 37, 70, `exit_on_paused` L115, `git` L72, 82, 181, `join_base` L87, `not_joined` L95, `now` L42, `request_partners` L137, `set_partners` L140, `wuji_base` L89, `wuji_partner` L86, `zone_set` L138 |
| `folders/paths.py` | `codeteam_jj.file_list` L43, `die` L54, 96, `git` L94, `lane_rec` L47 |
| `folders/rebase.py` | `ccjin_answer` L54, `codeteam_jj.wuji.status` L115, `find_tool` L17, 51, 71, `git` L122, `git_stdout` L63, 66, 67, `in_cover` L57, `team_env` L22, `touches_zone` L122 |
| `folders/receipts.py` | `codeteam_jj._git` L22, `codeteam_jj.save_paths` L25 |
| `folders/remove.py` | `cache_shell` L133, `codeteam_jj.remove_folder` L132, `codeteam_jj.wuji.remove` L130, `die` L42, 46, 53, 55, 65, 79, 82, 97, 136, `entry_path` L45, `git` L96, 101, 102, `raise_security_findings` L137 |
| `folders/retirement.py` | `die` L45, 47, 80, `generated_cache` L82, `now` L28, 104, 115, `raise_security_findings` L94, `save_record` L30, 106, 116 |
| `folders/reviews.py` | `FindingsLock` L52, 70, `die` L85, `hold_security_findings` L91, `now` L49, `run` L24, `security_findings` L83 |
| `folders/roots.py` | `ccjin_answer` L19, `find_tool` L16, `in_cover` L27 |
| `folders/setup.py` | `codeteam_jj.setup_repo` L33, `codeteam_tm.build_dirs` L40, `die` L44, `git` L43, `now` L45, `save_record` L45, `v55_zones` L38 |
| `folders/timings.py` | `codeteam_jj.resolve_revision` L46, `now` L49, 54, `record_row` L64, `report_slow_tests` L50, `slow_tests_flag` L42, `slowest_steps` L92, `stage2_record` L63 |
| `folders/validation.py` | `BUILD_OUTPUT_DIRS` L144, `changed_since` L28, `codeteam_jj._git` L36, `lane_rec` L216, `loose_owned_tests` L219, `no_check_judge` L85, `now` L51, `read_landing_rows` L24, `root_run_step` L223, `run_steps` L86, `team_env` L86, `test_folder` L149, `test_folders` L220, `touches_zone` L29, `tree_files` L85, 102, `unit_plan` L218, `zone_integration_tests` L102, `zone_tests` L69, 215, 217, 224 |
| `folders/zit.py` | `GATE` L65, `codeteam_jj._git` L193, `codeteam_jj.narrow_folder` L162, `codeteam_jj.refresh_with` L87, 156, `codeteam_jj.widen_folder` L89, `codeteam_jj.widen_for_run` L91, `codeteam_jj.zit_lock` L84, 146, `commit_receipts` L208, `now` L213, `zone_set` L49 |
| `folders/zones.py` | `codeteam_jj.add_zone_folder` L99, `codeteam_jj.exclusive` L94, `codeteam_jj.widen_folder` L168, `codeteam_jj.zit_lock` L167, `codeteam_tm.build_dirs` L127, `codeteam_tm.exclude` L127, `die` L195, `ensure_zone_branch` L74, `git` L25, `prepare` L123, `root_links` L120, `seed_folder` L128, `try_exclusive` L167 |
| `records/evidence.py` | `GATE` L69, 105, 115, `codeteam_jj.wuji.add_evidence` L63, `die` L69, 103, 114, `find_tool` L20, `git` L106, `landing_members` L82, `out` L46, 88, 97, 98, `team_env` L23 |
| `records/notices.py` | `die` L31 |

The program supplies `_land_ports.files`, `_land_ports.proc`, a system clock, the environment mapping, the process ID and the native command exception type. The logic uses the team's configuration, work-order storage, log and notification interface in `dan.ports.team.LandingTeam`. No landing module reads the legacy host or imports adapters. The ccjin 1.x command selection, levels, checks, receipt paths and evidence semantics remain for J6.

## Duplicates and Ting

- The 64 old implementations now have one home each in 21 job modules. Both G4 paths use `selected_nothing` and `zone_run_tip`. Join and ZIT share `finish_joined_folder`. Removal and retirement share `read_reviews`, `hold_reviews` and `mark_removed`. Folder removal also uses the common v5.5 guard.
- Sparse matching uses `dan.paths.sparse.in_sparse`. File queries use `dan.zone.storage`. Lock recognition, lock names, log summaries and history errors use their existing Dan modules.
- The December 13 Ting list contains no candidate item on the 64 assigned implementation paths. Candidate 9's former `in_sparse.py` was already gone on this branch. The following zero-based candidate indices intersected the changed tests. This is a comparison with the supplied JSON, without a fresh Ting index.
- 32 — The three unit copies of `FakeTeam.__init__` now use `dan.fakes.team.RequestTeam`. The record-race integration test retains the one real-filesystem fixture to exercise actual partial writes. Its read-race injections now target the file port.
- 78 — The publication evidence cases reuse the existing sets fixture in a fresh module, removing their duplicate `unit`.
- 79 and 80 — The retry cases reuse the existing refused-publication module's `land_change` and `verdict`. They also share `accept` and the same isolated entry.
- `Files.clone_tree` has one native implementation and a shared in-memory implementation. The common contract checks existing destinations, absent sources, link preservation and independent contents. An unsupported volume returns false. Only a successful clone triggers timestamp matching.

## Tests and ownership

The land lane owns the landing package files, its program composition, shared test setup, resolution tests and collected unit tests. The existing files and team ports, adapter, fakes and contract stay with their original owners. Jin picks up the collected tests under `tests-unit-land`, excludes them from `tests-unit-rest`, and keeps program, history and file contracts under their existing roots. The layer allowlist has no change.

The following 19 test scripts became normally collected unit files. Unit file effects run in `FakeFiles`, retries use `FakeClock`, commands use `FakeProc`, and evidence uses `FakeWuji`.

| Previous unit script | Collected unit test |
|---|---|
| `tests/unit/land-v55-ccwuji-join.py` | `tests/unit/test_land_folders_ccwuji_join.py` |
| `tests/unit/land-v55-ccwuji_folder_retry.py` | `tests/unit/test_land_folders_ccwuji_folder_retry.py` |
| `tests/unit/land-v55-cmd-zit.py` | `tests/unit/test_land_folders_cmd_zit.py` |
| `tests/unit/land-v55-cover_paths.py` | `tests/unit/test_land_folders_cover_paths.py` |
| `tests/unit/land-v55-ensure_zone_folder.py` | `tests/unit/test_land_folders_ensure_zone_folder.py` |
| `tests/unit/land-v55-folder-remove.py` | `tests/unit/test_land_folders_folder_remove.py` |
| `tests/unit/land-v55-folder-tm.py` | `tests/unit/test_land_folders_folder_tm.py` |
| `tests/unit/land-v55-init-no-covers.py` | `tests/unit/test_land_folders_init_no_covers.py` |
| `tests/unit/land-v55-lane-jin-toml.py` | `tests/unit/test_land_folders_lane_jin_toml.py` |
| `tests/unit/land-v55-owned_glob_matches.py` | `tests/unit/test_land_folders_owned_glob_matches.py` |
| `tests/unit/land-v55-receipt_path.py` | `tests/unit/test_land_folders_receipt_path.py` |
| `tests/unit/land-v55-remove-joined.py` | `tests/unit/test_land_folders_remove_joined.py` |
| `tests/unit/land-v55-require_tool_check.py` | `tests/unit/test_land_folders_require_tool_check.py` |
| `tests/unit/land-v55-retire-request.py` | `tests/unit/test_land_folders_retire_request.py` |
| `tests/unit/land-v55-widen_zone_folder.py` | `tests/unit/test_land_folders_widen_zone_folder.py` |
| `tests/unit/land-v55-wo_cut_folder.py` | `tests/unit/test_land_folders_wo_cut_folder.py` |
| `tests/unit/land-v55-zit-slow-tests.py` | `tests/unit/test_land_folders_zit_slow_tests.py` |
| `tests/unit/land-v55-zit_log_lines.py` | `tests/unit/test_land_folders_zit_log_lines.py` |
| `tests/unit/land-v55-zone_folder_paths.py` | `tests/unit/test_land_folders_zone_folder_paths.py` |

Setup cases from `land-v55-ccwuji-layer.py` now live in `test_land_folders_setup.py`. ZIT cases from `land-v55-zit-passes.py` live in `test_land_folders_validation.py`. The original file retains the real-file integration helpers. Folder exclusion tests from `land-v55-folder-tm-unit.py` share `test_land_folders_folder_tm.py`. The remaining mixed scripts keep their peer cases. Tests of the actual paused-join text and G4 receipt writes now run at the program boundary. The history resolution test includes the new folder package.

New tests in `test_land_folders_effects.py` and `test_land_folders_records.py` cover file rollback, receipt replay, sparse binary patches, clone isolation, live directories, seat and rebase gates, proof parsing, evidence priority and refusals, publication tips, approvals and finding receipts. The request-cut suite also checks byte-exact restoration after a failed add. The program contract in `test_land_folders.py::test_landing_team_contract` checks the entry’s Team and `dan.fakes.team.RequestTeam` against the same record bytes, readback, missing work order, log order and READY notification arguments. The real command is captured before delivery.

## Verification

Counts are **passed / skipped / failed / errors**. Full-suite starting counts come from the merged column of [W6](w6-merge.md). The explicit file selection was measured here before and after. Python was `/opt/homebrew/bin/python3.15` with `CODETEAM_MANIFEST=` from the worktree root. Each full suite was started once, with the runtime cutoff set at 575 seconds and at most ten seconds for shutdown. Partial counts use printed pytest progress symbols. The separate integration group sets `CODETEAM_TEST_GROUP=integration`.

| Suite | Before | W8a |
|---|---|---|
| `tests/program` | 144 / 0 / 0 / 0 | 146 / 0 / 1 / 0 |
| `tests/runtime` | 2820 / 26 / 10 / 19 | partial · 881 / 0 / 10 / 19 |
| `zone/tests` | 1322 / 340 / 1 / 0 | partial · 1197 / 340 / 3 / 0 |
| `zone/tests/integration with integration group` | 7 known failures per brief | 397 / 0 / 17 / 0 |
| `v2/tests` | 1900 / 241 / 0 / 0 | partial · 353 / 139 / 0 / 0 |
| `tests/unit` | 1341 / 0 / 0 / 0 | 1539 / 0 / 0 / 0 |
| `tests/zone` | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 |
| `tests/buildq` | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 |
| `tests/buildq_program` | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 |
| `lib/dan/contracts/*.py` | 329 / 13 / 0 / 0 | partial · 19 / 0 / 0 / 0 · split runs combined 331 / 13 / 0 / 0 |
| `tests/unit/test_dan_layers.py` | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 |
| `Explicitly selected unit files` | 456 / 0 / 55 / 0 | 467 / 0 / 45 / 0 |

### Scope and checks

- The focused set started with 50 files selected by source and function name. After extraction it includes the corresponding renamed files and two split files, including one new rollback case. Both runs also passed five subtests. The 45 remaining failing IDs were present in the baseline. Six stale seed assertions now verify the existing `wait=False` call. Four join-lock cases now isolate partner selection from the unrelated Git history parser and still check lock order, set changes and partner arguments.
- Normal unit discovery now includes 198 more passing cases, and the unit run passed 22 subtests. After adding the landing team contract and moving RequestTeam to shared fakes, a focused rerun of all folder unit files, the four new program tests, layers and team contracts passed 289 cases and five subtests. The full program row predates the fourth test. The layer checks are included in unit and also passed independently. The allowlist is unchanged.
- The prospective ownership check used `scripts/owners_check.py` with existing tracked plus non-ignored untracked files, excluding deleted paths. Of 4,610 files, zero were owned twice. The 164 unowned paths are outside lib/ and v2/. Jin and the lane manifest parse, all new test roots are covered, and every test named in the new package conditions exists.
- The entry smoke cases and golden files were unchanged. The program run timed out in the review-record hook's 30-second child process. Five folder, history and sparse-checkout program cases passed again on the first retry. The hook timed out on that retry and then passed in isolation in 13.71 seconds with its original timeout. Across the full run and targeted runs all 148 current program cases have passed at least once.
- The runtime run stopped after 585 seconds. The progress markers show the same failure and error counts as W6. It emitted no summary. Mapping the progress positions to a separate pytest collection gives all 29 IDs and statuses from [W6b](w6b-share.md#cases-requiring-the-external-environment), all in `test_v55_owner_gate.py`. This identification assumes unchanged collection order. Nine targeted runtime files then passed all 89 cases, covering the land loader, landing text and promotions, plan checks, checkout and initialization, and v5.5 environment.

- The default zone run stopped after 585 seconds. The targeted rerun passed 78 cases and reproduced W6's disk probe failure in `test_disk_free_gib_on_worktree` (0.0 GiB). Both `test_published_moves_release_landing_lock` cases initially reached the old test's subprocess guard when its evidence mock missed the new import. After patching the Wuji port the two cases and four comment-only cases all passed. These separately verified results leave the interrupted full-run count unchanged.
- The v2 run stopped after 585 seconds. The four tests in `v2/tests/test_patrol_ports.py`, selected by source references, passed on their own.
- The full contracts run stopped after 585 seconds in the first file, ccjin. All 77 file contracts passed on their own, including the new clone contract for both implementations. All other non-Jin contracts passed 227 cases with 13 skips. Of the 27 Jin cases, the first 19 passed in the whole run and seven more passed in the narrowed run before its cutoff. The final case, `test_batches[ccjin]`, passed alone in 292 seconds with automatic third-party pytest plugin loading disabled. Combined contract coverage was **331 passed and 13 skipped** across these runs.
- Additional integration scripts explicitly selected by filename passed 25 cases and three subtests on the first run. The other seven stopped when Wuji reported zero free bytes before creating a folder. The three scratch-repo fixtures now match `seam_repo` in `zone/tests/integration/conftest.py` by setting `--floor-bytes 0` at test initialization. All seven subsequently passed, including real G4 receipt replay, set refresh and lock retry. Production free-space checks remain unchanged. This group is separate from the seven integration failures named in the brief.
- Cross-section test fixtures now patch the module that imports each function, the clock, or the underlying Wuji port. The original assertions on stdout, ordering, lock release, file contents, exit codes and Wuji command arguments still apply. No production code in other FILES groups or in either loader was edited.
- The full integration group ran 414 cases. Its 17 failures comprise all seven from the brief, the real disk probe, eight Wuji disk refusals and one root-links mock. The three known seed tests expected an index process while the fixture made the Ting tool unavailable. The other known failures were the two G9 no-checks cases, the publish notification and the tool-check paths case.
- In the integration group, `test_zone_folder_root_links` first hit an old path-lookup mock. The test now patches the imported function and passed on rerun. A clean rerun without the diagnostic plugin passed all nine root-links, verdict-lock and clone cases. All eight cases of `test_land_v55_folder_widen_ccwuji_real.py` failed in the group. The log reports zero free bytes against a 10,000,000,000-byte floor, before folder creation in all eight cases. With a temporary test plugin adding `--floor-bytes 0` only to that file’s disposable Wuji initialization, all eight passed alongside the root-links case. The widening test file and production disk policy are unchanged. These nine passes are diagnostic results, excluded from the main counts.

### Pre-existing focused failures by script

- `tests/unit/land-v55-orc.py` — 1
- `tests/unit/land-v55-publish_batch.py` — 16
- `tests/unit/land-v55-publish_landing.py` — 26
- `tests/unit/land-v55-security-held.py` — 1
- `tests/unit/land-v55-tool_check.py` — 1

These scripts run explicitly under the land checks. Their filenames fall outside default directory pytest discovery. The failures include later publication work in `record_g7_tested`, existing mocks lacking a repository or the `published` keyword, and the tool-check paths case. No peer production code was changed to accommodate those fixtures.

### tests/program failures and errors from the full run

- `tests/program/test_service_entries.py::test_review_record_loads_zone_tool`

### zone/tests/integration with integration group failures and errors from the full run

- `zone/tests/integration/test_codeteam_disk_free_real.py::test_disk_free_gib_on_worktree`
- `zone/tests/integration/test_land_v55_folder_root_links.py::test_zone_folder_root_links`
- `zone/tests/integration/test_land_v55_folder_seed.py::test_missing_index_is_seeded_on_creation_and_reuse[integration]`
- `zone/tests/integration/test_land_v55_folder_seed.py::test_missing_index_is_seeded_on_creation_and_reuse[zone]`
- `zone/tests/integration/test_land_v55_folder_seed.py::test_zone_seed_starts_after_folder_lock_is_released`
- `zone/tests/integration/test_land_v55_folder_widen_ccwuji_real.py::test_folder_widen_skips_gone_literal[missing-literal]`
- `zone/tests/integration/test_land_v55_folder_widen_ccwuji_real.py::test_folder_widen_skips_gone_literal[check-lists-existing-only]`
- `zone/tests/integration/test_land_v55_folder_widen_ccwuji_real.py::test_folder_widen_skips_gone_literal[folders-lock]`
- `zone/tests/integration/test_land_v55_folder_widen_ccwuji_real.py::test_folder_widen_ccjin_covers`
- `zone/tests/integration/test_land_v55_folder_widen_ccwuji_real.py::test_folder_widen_cone_already_contains_files[check]`
- `zone/tests/integration/test_land_v55_folder_widen_ccwuji_real.py::test_folder_widen_cone_already_contains_files[widen]`
- `zone/tests/integration/test_land_v55_folder_widen_ccwuji_real.py::test_folder_widen_cone_already_contains_files[check-unrecorded-root-file]`
- `zone/tests/integration/test_land_v55_folder_widen_ccwuji_real.py::test_folder_widen_cone_already_contains_files[widen-unrecorded-root-file]`
- `zone/tests/integration/test_land_v55_g9_ccjin.py::test_validate_run_ccjin[no-checks-no checks-no checks]`
- `zone/tests/integration/test_land_v55_g9_ccjin.py::test_ccjin_validate[no-checks-pass]`
- `zone/tests/integration/test_land_v55_publish_tells_dependents.py::test_publish_tells_path_dependent_without_manifest_deps`
- `zone/tests/integration/test_land_v55_tool_check_command.py::test_tool_check_records_request[paths]`
