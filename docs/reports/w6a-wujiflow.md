# W6a landing history

Worktree `dan-w6a` at `d3ff0c146`. The shared lane owns all 62 source paths in this inventory. W6b owns the remaining consumers listed below. Of 62 original sources, 59 have been removed. Three are still required by those consumers. This checkout cannot pass the no-forwarder and no-host-loader requirements until the consumers move.

## Source moves

| Old path | Destination or disposition |
| --- | --- |
| `share/codeteam_ccwuji.py` | `lib/dan/adapters/wuji.py` |
| `share/codeteam_ccwuji_lock_held.py` | `lib/dan/model/wuji.py` |
| `share/codeteam_ccwuji_require_version.py` | `lib/dan/adapters/wuji.py` + `lib/dan/model/wuji.py` |
| `share/codeteam_jj.py` | `lib/dan/wujiflow/api.py` + `lib/dan/program/wujiflow.py` |
| `share/codeteam_jj_add_request_folder.py` | `lib/dan/wujiflow/folders.py` |
| `share/codeteam_jj_add_zone_folder.py` | `lib/dan/wujiflow/folders.py` |
| `share/codeteam_jj_ccwuji_commit.py` | `lib/dan/wujiflow/revisions.py` |
| `share/codeteam_jj_ccwuji_move_zones.py` | `lib/dan/wujiflow/moves.py` |
| `share/codeteam_jj_ccwuji_squash_settled.py` | `lib/dan/wujiflow/receipts.py` |
| `share/codeteam_jj_commit_files.py` | `lib/dan/wujiflow/coverage.py` |
| `share/codeteam_jj_current_commit.py` | `lib/dan/wujiflow/revisions.py` |
| `share/codeteam_jj_description.py` | Deleted. No production caller |
| `share/codeteam_jj_exclusive.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_file_list.py` | `lib/dan/wujiflow/revisions.py` |
| `share/codeteam_jj_fix_diff.py` | `lib/dan/wujiflow/revisions.py` |
| `share/codeteam_jj_fix_folder.py` | `lib/dan/wujiflow/folders.py` |
| `share/codeteam_jj_fold_fix.py` | `lib/dan/wujiflow/squashes.py` |
| `share/codeteam_jj_folder_sparse.py` | Deleted. No production caller |
| `share/codeteam_jj_git.py` | `lib/dan/adapters/git.py` |
| `share/codeteam_jj_git_noise.py` | Pending W6b zone_rules |
| `share/codeteam_jj_held_back.py` | `lib/dan/wujiflow/moves.py` |
| `share/codeteam_jj_history.py` | `lib/dan/wujiflow/api.py` |
| `share/codeteam_jj_join.py` | `lib/dan/wujiflow/receipts.py` |
| `share/codeteam_jj_land.py` | `lib/dan/wujiflow/landing.py` |
| `share/codeteam_jj_load_with_host.py` | Pending four W6b file loaders |
| `share/codeteam_jj_lock_holder.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_manifest.py` | `lib/dan/wujiflow/api.py` |
| `share/codeteam_jj_manifest_path.py` | `lib/dan/wujiflow/api.py` |
| `share/codeteam_jj_messages.py` | Deleted. No production caller |
| `share/codeteam_jj_move_zones.py` | `lib/dan/wujiflow/moves.py` |
| `share/codeteam_jj_narrow_folder.py` | `lib/dan/wujiflow/coverage.py` |
| `share/codeteam_jj_publish.py` | `lib/dan/wujiflow/landing.py` |
| `share/codeteam_jj_put_folder_on.py` | Deleted. No production caller |
| `share/codeteam_jj_record_commit.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_recorded.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_refresh_with.py` | `lib/dan/wujiflow/coverage.py` |
| `share/codeteam_jj_release_folder.py` | `lib/dan/wujiflow/coverage.py` |
| `share/codeteam_jj_remove_folder.py` | `lib/dan/wujiflow/folders.py` |
| `share/codeteam_jj_reset_integration.py` | `lib/dan/wujiflow/landing.py` |
| `share/codeteam_jj_resolve_revision.py` | `lib/dan/wujiflow/revisions.py` |
| `share/codeteam_jj_rework.py` | `lib/dan/wujiflow/squashes.py` + `lib/dan/wujiflow/message.py` |
| `share/codeteam_jj_run.py` | `lib/dan/adapters/git.py` + `lib/dan/adapters/proc.py` |
| `share/codeteam_jj_save_paths.py` | `lib/dan/wujiflow/coverage.py` |
| `share/codeteam_jj_seen_changes.py` | Deleted. No production caller |
| `share/codeteam_jj_settle_receipts.py` | `lib/dan/wujiflow/receipts.py` |
| `share/codeteam_jj_setup_repo.py` | `lib/dan/wujiflow/setup.py` |
| `share/codeteam_jj_show.py` | `lib/dan/wujiflow/revisions.py` |
| `share/codeteam_jj_sparse_list.py` | `lib/dan/adapters/git.py` |
| `share/codeteam_jj_squash.py` | `lib/dan/wujiflow/squashes.py` |
| `share/codeteam_jj_squash_out.py` | `lib/dan/wujiflow/revisions.py` |
| `share/codeteam_jj_squash_recorded.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_try_exclusive.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_unchanged_since.py` | `lib/dan/wujiflow/revisions.py` |
| `share/codeteam_jj_uncovered_paths.py` | `lib/dan/wujiflow/coverage.py` + `lib/dan/paths/sparse.py` |
| `share/codeteam_jj_widen_folder.py` | `lib/dan/wujiflow/coverage.py` |
| `share/codeteam_jj_widen_for_run.py` | `lib/dan/wujiflow/coverage.py` |
| `share/codeteam_jj_withdraw.py` | `lib/dan/wujiflow/squashes.py` |
| `share/codeteam_jj_would_merge.py` | `lib/dan/wujiflow/landing.py` |
| `share/codeteam_jj_write_record.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_zit_lock.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_zit_try_lock.py` | `lib/dan/wujiflow/state.py` |
| `share/codeteam_jj_zone_file.py` | `lib/dan/wujiflow/state.py` |

The old workflow loader, live host lookups and per-call subprocess overrides are no longer used by history. The landing entry composes a workflow from explicit Git, checkout Git, Wuji, file and clock ports. It supplies the current manifest path and holder identity at call time. The program binds the existing W8 text report, Wuji command, lock and result names. Git runs through Proc. Checkout reads and resets still use `git -C`, while history runs the Homebrew Git in the selected working directory.

## Cross-worker dependencies

- `share/codeteam_commit_of.py` reads `codeteam_jj.GIT` when `bin/land_v55/core/validation/cmd_promote.py` checks the target. The old module now contains the temporary Git constant import and the original lib path setup. A fresh process with only share on PYTHONPATH successfully imported commit_of. W6b can import it directly from `dan.paths.wuji`.
- `share/codeteam_zone_rules.py` binds `codeteam_jj_git_noise.jj_git_noise` to `ZoneRules.git_noise`. The W4 zone code calls that port. The original helper remains pending W6b. Neither zone nor buildq imports the history workflow.
- `share/codeteam_hang.py`, `share/codeteam_kinds_pytest.py`, `share/codeteam_launchd.py` and `share/codeteam_tm.py` open `codeteam_jj_load_with_host.py` by filename. The file and its live view still serve those consumers. Removing it before W6b would prevent land from importing launchd and tm.
- The old `share/codeteam_ccwuji.py` loaded `codeteam_stale_index_lock.py` by path. The entry now passes its existing `remove_stale_index_lock` operation to the Wuji adapter. No W6b module was edited.

## Land access inventory

A whole-tree search of the base and working tree included Python, extensionless commands, quoted names, shell, launchd plists, manifests and tests. No executable shell or plist directly loads these modules. The historical `share/codeteam_jj_` restart prefix still covers promotions from older revisions. The existing `lib/dan/` restart rule covers the new code. Test literals in `test_codeteam_program_modules.py` build miniature repositories.

- `bin/codeteam-land` previously put share and lib on the import path and imported `codeteam_jj`. It now imports `workflow` from `dan.program.wujiflow` and binds the result under the original namespace name. Share remains on the path for W6b.
- `bin/land_v55/session/api_resume/history_problem.py` added share and imported the module for `codeteam_jj_history` and `JjError`. It now calls `workflow().history(str(manifest))` and imports the model error.
- `bin/land_v55/session/api_resume/_zone_zit_free.py` used the same path and import for `zit_try_lock` and `JjError`. It now uses `workflow().zit_try_lock` and the model error.
- The remaining sections retain their names. Core files execute against the entry namespace, bound sections use `host.codeteam_jj`, and check-manifests reads `cl.codeteam_jj`. The local aliases are `seam` in hold_checked and carry_receipts and `lib` in widen_request_folder. The paused replay no longer passes the deleted `run=None` argument. A separate comparison of the test’s AST results against this table matched all 48 names and all reader paths.


The entry test resolves all 48 names read across 78 sections in a fresh interpreter. Paths below are relative to `bin/land_v55/`.

| Name before and after | Readers |
| --- | --- |
| `ACTOR` | `paused_move.py` |
| `JjError` | `add_evidence.py`, `ccwuji_folder_retry.py`, `cmd_fold.py`, `cmd_folder_remove.py`, `cmd_folder_widen.py`, `cmd_join.py`, `cmd_squash.py`, `cmd_zit.py`, `core/review/finish_ended_folders.py`, `core/wo_trees/cmd_wo_cut.py`, `ensure_zone_folder.py`, `held_squash_rows.py`, `hold_target.py`, `jj_failures.py`, `keep_moved_approval.py`, `land_on_lock_regen.py`, `land_under_zit_lock.py`, `move_published_zones.py`, `pass_stands.py`, `paused_replay.py`, `release_set_folders.py`, `release_squash.py`, `remove_joined.py`, `report_moved_zone.py`, `request_partners.py`, `retry_zone_moves.py`, `session/check_manifests/main.py`, `squash_commit.py`, `standing_approval.py`, `widen_zone_folder.py`, `wuji_base.py` |
| `JoinResult` | `not_joined.py` |
| `LOCK_NAME` | `folder_lock_path.py` |
| `Landing` | `land_on_lock_regen.py`, `land_under_zit_lock.py`, `refuse_conflicted_landing.py` |
| `PublishRefused` | `publish_batch.py`, `publish_landing.py` |
| `STATE_FOLDER` | `ensure_ccwuji_repo.py`, `folder_lock_path.py` |
| `ZIT_LOCK_PREFIX` | `hold_checked.py` |
| `ZoneMove` | `keep_moved_approval.py`, `move_zones_onto.py`, `paused_move.py`, `report_moved_zone.py` |
| `_exclusive` | `ensure_zone_branch.py`, `ensure_zone_folder.py` |
| `_git` | `carry_receipts.py`, `cmd_docs_land.py`, `cmd_zit.py`, `commit_g7_receipts.py`, `commit_header.py`, `docs_seat_commit.py`, `member_descriptions.py`, `plain_zit_run.py`, `request_squash_ref.py`, `squash_member_subjects.py`, `squash_paths.py`, `squash_wos.py` |
| `_lock_held` | `ccwuji_folder_retry.py` |
| `_try_exclusive` | `hold_checked.py` |
| `add_request_folder` | `wo_cut_folder.py` |
| `add_zone_folder` | `ensure_zone_folder.py`, `integration_folder.py` |
| `codeteam_ccwuji` | `add_evidence.py`, `cmd_docs_land.py`, `cmd_join.py`, `land_on_lock_regen.py`, `pass_stands.py`, `paused_replay.py`, `remove_request_tree.py`, `report_moved_zone.py`, `request_partners.py`, `wuji_base.py` |
| `commit_files` | `commit_receipts.py`, `core/docs_pass/stamp_in_landing.py` |
| `current_commit` | `cmd_fix_folder.py` |
| `file_list` | `request_folder_target.py`, `tree_files.py`, `zone_folder_paths.py` |
| `fix_diff` | `cmd_approve.py`, `kept_approval.py` |
| `fix_folder` | `cmd_fix_folder.py` |
| `fold_fix` | `cmd_fold.py` |
| `join` | `cmd_fold.py`, `cmd_join.py`, `join_base.py` |
| `land` | `land_under_zit_lock.py` |
| `move_zones` | `move_zones_onto.py` |
| `narrow_folder` | `cmd_zit.py` |
| `publish` | `publish_batch.py`, `publish_landing.py` |
| `refresh_with` | `cmd_zit.py` |
| `release_folder` | `release_set_folders.py` |
| `remove_folder` | `cmd_fold.py`, `remove_request_tree.py` |
| `reset_integration` | `reset_onto.py` |
| `resolve_revision` | `cmd_approve.py`, `cmd_land_change.py`, `cmd_land_verdict.py`, `cmd_send_back.py`, `cmd_show.py`, `cmd_would_merge.py`, `hold_target.py`, `release_squash.py`, `squash_commit.py`, `zit_slow_tests.py` |
| `rework` | `cmd_squash.py` |
| `save_paths` | `carry_receipts.py` |
| `settle_receipts` | `paused_move.py` |
| `setup_repo` | `ensure_ccwuji_repo.py` |
| `show` | `cmd_show.py` |
| `sparse_list` | `cmd_folder_widen.py`, `widen_request_folder.py` |
| `squash` | `cmd_squash.py` |
| `squash_out` | `cmd_squash.py`, `cmd_squash_withdraw.py`, `move_zones_onto.py`, `zone_squash.py` |
| `squash_recorded` | `cmd_set.py` |
| `unchanged_since` | `check_landing_approval.py`, `kept_approval.py` |
| `uncovered_paths` | `cmd_folder_widen.py`, `widen_request_folder.py` |
| `widen_folder` | `cmd_zit.py`, `widen_request_folder.py`, `widen_zone_folder.py`, `wo_cut_folder.py` |
| `widen_for_run` | `cmd_zit.py` |
| `withdraw` | `cmd_squash_withdraw.py` |
| `would_merge` | `cmd_would_merge.py`, `docs_seat_squash.py` |
| `zit_lock` | `cmd_docs_land.py`, `cmd_fold.py`, `cmd_join.py`, `cmd_squash.py`, `cmd_squash_withdraw.py`, `cmd_zit.py`, `core/review/clean_idle.py`, `core/review/finish_ended_folders.py`, `paused_move.py`, `widen_zone_folder.py` |

## Duplicates and Ting candidates

Indices are zero-based in the 2026-12-13 Dan JSON.

| Index | Disposition |
| --- | --- |
| 9 | The landing predicate had already moved by W4. The other copy in jj_uncovered_paths was removed. Both callers use `dan.paths.sparse`. |
| 10 | File locks, record writes, receipt reads and process execution moved behind Files, Git, Wuji, Clock and Proc. The cited widen_state source was already absent at this base. The other share effects are W6b's. |
| 65 | Both fix-folder `call` helpers were deleted. One parameterized fake-files test covers existing folders and rejected IDs before creation. |
| 82 | Narrow and widen use the shared fake-process wait observation in `dan.testing.wujiflow.HistoryCommands`. Neither spy remains. |
| 84 | The duplicated real-lock assertions became one main/worktree case on FakeFiles and FakeGit. |

The adapter inventory lists eight Git wrapper locations across Dan. Only `share/codeteam_jj_git.py` belonged to W6a. Its sibling runner and direct calls for sparse config, the common directory, receipt blobs, checkout listing and reset now use the same adapter. The other seven historical inventory locations were `bin/land_v55/core/shared/git.py`, `bin/land_v55/git_stdout.py`, `bin/land_v55/session/check_team/git.py`, `bin/land_v55/session/git/git.py`, `bin/land_v55/session/rt/git.py`, `share/claude-hooks/provenance_hook/git.py` and `zone/zone_tool/git.py`. None was a W6a share wrapper. Wuji version checks, actor and key handling, refusal diagnostics, held-lock waits and verb construction use the existing Wuji boundary. No layer exception was added.

## Test moves

- `zone/tests/test_codeteam_ccwuji_history.py` replaces real revision, squash, land, back-out, publish, fold and rework cases. `test_codeteam_ccwuji_checkouts.py` covers sparse changes, request batching, real branch names in the fake object store, partner conflicts and folder removal.
- `test_codeteam_ccwuji_replay.py` replaces the real after-publish, carried-work, vanished-folder and concurrent-origin cases. It checks the local branch, remote ref, integration and outstanding squash independently.
- `test_codeteam_ccwuji_receipts.py` covers competing receipt renames, changed directories, nonreceipt conflicts and a dirty zone. The fake receives explicit rename pairs. It does not implement Git's rename similarity heuristic. A paused-folder string from the Wuji answer is converted to the path type the port expects.
- `test_codeteam_ccwuji_setup.py` covers repeat initialization, foreign hooks and adding Jin. The shared guard contract checks evidence and hook installation on both linked fakes and the installed tool. The real seed test still checks local and bare-repository Git maintenance settings, which are supplied by the seed itself.
- `test_codeteam_ccwuji_requests.py` and `test_codeteam_jj_revisions.py` use the in-memory ports for selective saves, joins, partner merges, trials and revision reads. Shared setup is in `lib/dan/testing/wujiflow.py`. The linked variant of FakeWuji writes to FakeGit so the workflow can observe the resulting refs, trees, worktrees, subjects and trailers through a separate port.
- Holder and linked-worktree tests share the fake lock implementation. Tests specific to the retired operations were removed. The former put-folder-on absence assertion now observes Wuji refresh. The loader's six existing tests remain while W6b still uses the loader.
- One W6a workflow integration case still exercises the installed ccwuji against a documentation-only request squash. Other real checks exercise the installed version, the test seed, deliberate floor refusal and index lock handling directly at the command or adapter boundary. The W4 widen-state case exercises zone. Existing W8 landing integration scripts remain real. Only disposable repositories use a zero disk floor. The deliberate refusal test still sets and checks its own high floor.
- Existing argv and diagnostic tests use FakeProc, FakeFiles and FakeClock. The `wire` fixture still composes real adapter code over those fakes to verify exact commands and response handling. Some cases therefore exercise more than one layer. The strict one-level requirement is still open.

## Verification

Python 3.15.2 from the worktree root with an empty `CODETEAM_MANIFEST`. The two zone directories were run separately. Within `zone/tests` the unit and integration runs were separated because two pre-existing test modules have the same basename.

| Suite | Base | W6a |
| --- | --- | --- |
| `tests/program` | 143 passed | 144 passed including the binding check |
| `v2/tests` | 1,900 passed, 241 skipped | 1,900 passed, 241 skipped |
| `tests/unit` | 1,306 passed | 1,306 passed |
| `tests/zone` | 887 passed, 74 skipped | 887 passed, 74 skipped |
| `zone/tests` excluding integration | 1,149 passed | 1,224 passed |
| `zone/tests/integration` default group | 112 passed, 368 skipped, 27 failed, 28 errors | 104 passed, 340 skipped, 1 failed |
| `tests/runtime` | 2,820 passed, 26 skipped, 10 failed, 19 errors | Same counts and failing IDs |
| `tests/buildq` | 372 passed | 372 passed |
| `tests/buildq_program` | 11 passed | 11 passed |
| `lib/dan/contracts/*.py` | 304 passed, 13 skipped | 327 passed, 13 skipped across runs |
| Additional `tests/unit/land-v55-*.py` | 1,387 passed, 107 failed | 1,387 passed, same 107 failed |

- The combined contracts run passed 323 cases with 13 skips. Four guard cases were added afterwards and the complete Wuji suite passed all 46. A final run of the Git and Wuji contracts together passed all 84. The combined total counts overlapping cases once.
- With `CODETEAM_TEST_GROUP=integration`, 68 real Git and ccwuji cases passed before the last test conversions. This is a historical intermediate count. The later focused run passed all ten remaining real cases selected from the ccwuji, jj and stale-index test files and four new guard contract cases.
- The runtime failures and errors are in `test_v55_owner_gate.py`. The sandbox denies `ps` and tmux socket creation and cannot reliably observe process children. The remaining integration failure is `test_codeteam_disk_free_real.py::test_disk_free_gib_on_worktree`, where the sandbox reports zero bytes. The original assertion still requires a positive value.
- The separate hyphenated integration scripts produced 396 passes, 311 skips and three failures. Replaying the two affected files at the base and after the move gave the same three failing IDs and nine passes in both runs. The approvals-by-commit fixture lacks a repo field and two zit-skip rows hit the default Wuji disk floor. For the supplementary legacy comparisons a temporary pytest launcher read changed Python sources directly from the base Git objects in memory.
- `ccjin checks --json` accepted 68 checks. The layer test passed with the nine existing W8 comments unchanged and no import exceptions. The owners checker saw 4,666 existing and untracked files, zero overlaps and zero unowned paths under lib or v2. It still lists 179 unowned files elsewhere.
- The interface extractor and checker received the same working file list, including untracked additions. Eight lanes, zero missing items and zero missing documents in the repository-only regeneration. Empty external team and launchd roots kept the live checkouts out of scope. The previous nine external-only fixed paths in the buildq, hooks and runtime documents were retained after this check. Their external references have not been independently verified. Only `docs/interfaces/shared.md` changed.

### Import depth

`ccjin` 2.0.4 declined `prove --plan` because the repository uses Jin 1 check tables. The W3b/W3c approximation traced runtime imports, source-loader execution and pytest fixture dependencies, collapsed strongly connected components and counted edges from the test file. The maximum was seven links before and seven after, also measured in fresh interpreters per file for 23 retained baseline files and 30 current files. Deleted modules were excluded. This is an estimate without Jin registration data.

- Before, `test_codeteam_ccwuji.py` reached `test_codeteam_jj.py`, `codeteam_jj`, `codeteam_jj_load_with_host`, `codeteam_jj_history`, `manifest.reader`, `model.files` and `model.errors`.
- After, the same test reached `conftest`, `program.wujiflow`, `adapters.proc`, `model.process`, `model.files`, `model.errors` and `model.history`. The lock-holder test alone fell from seven links to six.
