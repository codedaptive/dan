# W6b share migration

The baseline is Dan `d3ff0c146` on `dan-w6b`. Of 180 Python paths in scope, 117 now use implementations in `lib/dan`, six Time Machine fragments joined their existing parent and one unused helper was deleted outright. The 56 retained paths comprise ten hook programs, one Wuji dependency, four runtime modules and 41 landing modules. The table below identifies all 180 paths and their callers.

## Decisions and removals

- Test selection, Cargo reach and record parsing share the new pure `dan.testsel` package. Batch decisions, attribution, document fixes, carried orders, diffs, findings and rechecks share the new pure `dan.review` package. Both have package promises and tests. No future runtime, landing or Wuji package was created here.
- The existing path, time, failure and data packages own reusable rules. Queue, zone and team code take operating system dependencies at the call site. `dan.program` handles machine-specific bindings, including the pytest plugin, launchctl invocation, mail, tool lookup and walls. The installer and both mail senders use package imports. The ten W5 hook entries remain at their settings paths.
- `share/codeteam_nested_crate.py` had only the fixture in `tests/integration/conftest.py`. Removed both it and `tests/integration/nested-crate.py`. No production import, computed loader, settings, shell or plist caller was found.
- Removed test-only `share/lane_own_owns.py`. The existing implementation in `dan.hooks.zone_guard.ownership` already served live calls. Folded the standalone `tests/unit/lane-own-owns.py` cases into `tests/unit/test_lane_own_owns.py` against that implementation.
- Removed the test-only command and file wrapper `share/codeteam_jin_receipts_passing.py`. Its W5 hook mention was explanatory. Kept `dan.jin.crossing.passing` and exercised the earlier-list and removal cases with fake files. Combined the two same-named zone tests in `zone/tests/test_codeteam_jin_receipts_passing.py`, eliminating the baseline collection conflict.
- Removed the separate land `core/landing/step_failed.py` and `core/runners/launchd_reinstall.py` and their ORDER entries. Step outcomes now have one rule in `dan.failures.integration`. Launchd wait, bootstrap retry, reinstall and previous-label handling use `dan.adapters.launchd.Launchctl`. The model owns label constants and conversions, including the Herdr label formerly in `v2/codeteam2/herdr/launchd_label.py`. The W5 fake is shared.
- Removed the second kill/sysctl reader in favor of `ProcAdapter.pid_alive`. Merged worktree team extraction, generated crossing, Vitest file and count parsing, run statistics, kinds switching, cleanup shell commands and timestamp formatting into the existing or consolidated rules shown below. The original module names have no forwarding files.
- The six Time Machine siblings now share the cache and globals of `share/codeteam_tm.py`. This preserves its standalone path load as well as the runtime and landing imports. It still needs W7 operating system integration.
- W6a boundaries were left intact. `lib/dan/program/zone_rules.py:2` imports `jj_git_noise` from `codeteam_jj_git_noise`. `share/codeteam_commit_of.py:5,14` uses `codeteam_jj.GIT`. Conversely, `share/codeteam_ccwuji.py:12–15,41` loads `share/codeteam_stale_index_lock.py` by filename and supplies its process runner. That path must survive until the W6a caller moves. The Wuji adapter also checks lock identity and has different diagnostics. These two paths remain to reconcile in wujiflow. The old host-piece loader is no longer needed by the consolidated hang, kinds, launchd or Time Machine code.

## Ting candidates

Indices are zero-based positions in the supplied 2026-12-13 JSON. This is a source comparison against that export. No fresh Ting index was built.

| Index | Evidence and disposition |
| --- | --- |
| 8 | W5 removed the deep Python hook directory tree. Only the ten path entries remain. |
| 9 | The sparse-path candidate involves `codeteam_jj_uncovered_paths`, owned by W6a. No edit to that worker’s modules. |
| 10 | The old share hub no longer supplies the build queue runner, slot and zone-tool with these effects. Disk capacity uses a process port, generated keys and lane ownership use file inputs, receipts use the common crossing rule and mail uses files and a clock. The old `codeteam_run_planned` and `lane_walls_load_walls` paths were gone at the baseline. All seven landing-only command sites listed below now take their inputs from the entry. The JJ exclusive, settle-receipts, try-exclusive and widen-state sites belong to W6a. |
| 20 | W5 removed the effort_mode hub. The path entry delegates to the hook package. |
| 21 | W5 removed the restart_refuse file reader from share. Its seat-mark rule is in the hook package. |
| 24 | W5 split root hook effects into package logic and program bindings. The path entry set is unchanged in W6b. |
| 25 | W5 moved harness guard readers to the hooks package. |
| 26 | W5 moved provenance readers and process work out of the old provenance_hook directory. |
| 27 | W5 moved the zone guard out of share. W6b removed its remaining legacy ownership and generated-file bindings. |
| 28 | W4 had already removed the watchdog copy. W6b deleted the land reinstall wrapper and bound the same Launchctl implementation. |

The W8-only sites in candidate 10 are `share/codeteam_failing_test_callees.py`, `share/codeteam_interface_blast.py`, `share/codeteam_seed_zones.py`, `share/codeteam_unlanded_commits.py`, `share/codeteam_unscoped_reach.py`, `share/codeteam_warm_itest.py` and `share/lane_branch_head.py`. All seven files remain at their W8 paths. The direct subprocess calls are gone. Land supplies the process port for Git, tool queries and working tree reads. It preserves the 60-second limit for callers and callees, inherited stdin and the checked Git directory lookup. The blocking and nonblocking itest paths now use one lock implementation, backed by the file port. The queue invokes the host’s bound batch callee query. This is separate from the v55 stack frame query named `failing_test_callees`.

## Verification

All pytest commands used the checkout root, Homebrew Python 3.15 and an empty `CODETEAM_MANIFEST`. The before tree was a local archive of the exact baseline. Counts are passed / skipped / failed / errors. Subtests are shown separately. The baseline zone unit and integration runs were split to avoid the duplicate module basename. The after run collected the directory together.

| Suite | Before | After |
| --- | ---: | ---: |
| tests/program, unchanged | 143 / 0 / 0 / 0 | 143 / 0 / 0 / 0 |
| v2/tests | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 |
| tests/unit | 1306 / 0 / 0 / 0 | 1341 / 0 / 0 / 0 |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 |
| zone/tests | 1261 / 368 / 27 / 28 | 1258 / 368 / 27 / 28 |
| tests/runtime | 2820 / 26 / 10 / 19 | 2820 / 26 / 10 / 19 |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 |
| tests/buildq_program | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 |
| lib/dan/contracts | 304 / 13 / 0 / 0 | 304 / 13 / 0 / 0 |
| tests/unit/test_dan_layers.py, included above | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 |

- v2 passed 2,027 subtests on both sides. Unit passed 17 additional subtests after conversion. Converted standalone newest-write, order-trees, stale-target and stale-copy cases to collected tests. Mail, manifests, ownership, cargo, pruning and selection use injected inputs or `dan.fakes`. Shared file and queue fixtures live in `dan.testing`. The cleanup fixture uses the shared file store, its clock and a fake process table. It records detached commands without loading the full queue. The Git fixture projects commit history and file contents from FakeGit through FakeProc. Warm-clone and itest lock tests now contend on FakeFiles. Added process-error coverage for the disk probe. The real macOS capacity case uses program wiring. The standalone kinds tests now cover named and unnamed selection and the probe argument filter.
- Four branch tests moved from `zone/tests/integration/test_lane_branch_head.py` to `tests/unit/test_lane_branch_head.py`. Five Git history cases moved from `tests/integration/test_codeteam_unlanded_commits.py` to `tests/unit/test_codeteam_unlanded_commits.py`. Five more moved from `tests/integration/unscoped-reach.py` to `tests/unit/test_codeteam_unscoped_reach.py`. This accounts for 14 of the new unit passes and the four fewer passes in zone after the earlier extra disk case.
- The real runtime owner gate could not create tmux sockets or perform required process operations. The real zone runs saw zero available bytes against Wuji’s 10,000,000,000-byte floor. The independent macOS capacity check also returned 0.0 GiB. The same node IDs failed or errored on both sides. The final section lists them individually.
- All 68 declarations loaded in `ccjin checks`. The declared share command passed 830 cases, 17 subtests and its standalone scripts. The separate `tests/unit/land-v55-share-bindings.py` case exercised the entry and the seven command paths with fake files and processes. Focused tests are overlapping evidence and are excluded from the totals. The shell walls suite reported 142 passes. Direct execution of cargo-folders, prune-reused, land-v52-service and land-check-team-labels passed 5, 10, 14 and 1 cases respectively.
- Ownership was evaluated using the prospective tracked file set including new paths and excluding deleted paths. The baseline had 179 unowned files and no double ownership. The new tree has 4,633 paths, 178 unowned outside `lib/` and `v2/`, and zero owned twice. Moved files stay in the shared lane. The deleted lane ownership wrapper reused an existing hooks-owned implementation. The layer allowlist is unchanged.
- Interface generation and checking used empty external team and LaunchAgents roots so neither live checkout was traversed. The check found zero missing items or documents. The eight generated documents omit machine-local fixed-path entries for six hooks, the build queue, watchdog and mail forwarder. Those programs still exist. Tracked settings, scripts and plists were searched separately. The tracked `share/com.bob.ssh-agent-link.plist` contained no retired module name. Current import instructions in `zone/docs/SPEC.md` and `docs/lanes/runtime.md` now point at packages. Historical inventories and decision records retain their original paths.

### Jin import depth

The maximum measured depth was **five links before and five after**. These are Jin recordings of the changed test groups, including program wiring tests. The counts below overlap and do not describe every test in Dan. A link is one recorded local import from the test file, with cycles counted as one component. No steady-state import depth was inferred from filenames or the layer table.

- The common 79 test modules recorded 631 passes before and 660 after in isolated copies with `ccjin prove --record --json`. The converted cleanup group recorded 20 on each side, with four links at most on each side. A separate 146-case command and launchd group included the queue batch and Git cases. Jin’s default environment skipped the five original integration-only Git tests. Running those five again in isolation with the integration group enabled recorded all five passes. All 146 migrated cases passed. The last focused run of the lock and host bindings recorded 18 baseline and 53 migrated cases, including the cleanup cases and newly collected Git tests.
- `tests/unit/test_lane_leg_ran.py::test_leg_ran[exit-five]` went from five links to three. Its old chain ran through `share/lane_leg_ran.py` → `share/lane_ran_no_tests.py` → `share/lane_shows_ran.py` → `lib/dan/failures/vitest_summary.py` → `lib/dan/failures/strip_colour.py`. It now goes through `lib/dan/failures/runs.py` → `vitest_summary.py` → `strip_colour.py`. The generated-crossing test’s allowed case went from five to two through `dan.paths.walls` and `dan.paths.patterns`.
- A deepest case on both sides is `tests/unit/test_codeteam_batch_queue_skipped.py::test_skipped_step_is_no_failure[compile]`. Its first three links remain `share/codeteam_queue_batch.py` → `share/codeteam_batch_verdict.py` → `share/codeteam_batch_fix_finding.py`. The last two changed from `share/codeteam_compile_folder_zone.py` → `share/codeteam_batch_name.py` to `lib/dan/review/findings.py` → `lib/dan/model/records.py`.
- Another migrated five-link path is `zone/tests/test_launchd.py` → `lib/dan/program/services.py` → `lib/dan/adapters/proc.py` → `lib/dan/model/process.py` → `lib/dan/model/files.py` → `lib/dan/model/errors.py`. Jin flagged broad reads for the 12 cases loading the complete landing entry in `test_codeteam_step_run_build.py` and the separate entry binding case. The latter had four links.

## Module and caller inventory

The source column is relative to the checkout at `d3ff0c146`. Retained files keep that path. Each destination names the implementation or the future package that covers the remaining callers. The caller columns give baseline file and line numbers. They include whole-name text matches across tracked code, scripts, settings, plists, tests, fixtures and strings, including comments and decoys to make the search auditable. A name match alone does not demonstrate execution. The loader lines for computed sibling filenames were added by inspecting the four loops. Documentation, validation receipts and ownership or coverage declarations are excluded as non-callers. The two executable Jin plugin commands are included.

| Original path | Destination | Program, module or configuration references | Tests and fixtures |
| --- | --- | --- | --- |
| `share/claude-hooks/agent-effort-guard.py` | Path entry → `dan.hooks` | `lib/dan/hooks/agent_effort_guard/bakeoff.py:1`<br>`lib/dan/hooks/agent_effort_guard/config.py:3` | `tests/program/test_child_entries.py:89,97`<br>`tests/program/test_entry_points.py:16,62`<br>`tests/runtime/integration/test_zone_guard_home_neutral.py:42,68,112`<br>`zone/tests/integration/test_agent_effort_guard_hook.py:1,14,35,146,157` |
| `share/claude-hooks/ccwuji-snapshot-run.py` | Path entry → `dan.hooks` | `lib/dan/hooks/snapshot.py:7`<br>`lib/dan/hooks/zone_guard/ccwuji_snapshot.py:5,17,23` | `tests/program/test_child_entries.py:31`<br>`tests/runtime/integration/test_zone_guard_ccwuji_snapshot.py:90` |
| `share/claude-hooks/effort-mode.py` | Path entry → `dan.hooks` | `lib/dan/hooks/session.py:51`<br>`teams/dan.toml:467` | `tests/program/test_entry_points.py:16`<br>`tests/program/test_service_entries.py:97`<br>`tests/runtime/integration/test_v55_init_bundle_install.py:39,130`<br>`tests/runtime/integration/test_zone_guard_home_neutral.py:50,68`<br>`zone/tests/test_zone_guard_status.py:1` |
| `share/claude-hooks/harness-guard.py` | Path entry → `dan.hooks` | `lib/dan/hooks/harness_guard/part_target.py:44`<br>`teams/dan.toml:495` | `tests/program/test_entry_points.py:16`<br>`tests/program/test_service_entries.py:84`<br>`tests/runtime/integration/test_zone_guard_harness_archive.py:13,219,249,263`<br>`tests/runtime/integration/test_zone_guard_harness_words.py:11`<br>`tests/runtime/integration/test_zone_guard_home_neutral.py:33,71`<br>`tests/runtime/integration/test_zone_guard_hook_wiring.py:59,61`<br>`tests/runtime/integration/test_zone_guard_run_hook.py:14,23` |
| `share/claude-hooks/provenance.py` | Path entry → `dan.hooks` | `bin/land_v55/session/doors/unit_provenance.py:7`<br>`lib/dan/hooks/provenance/add_trailers.py:3,7`<br>`lib/dan/hooks/provenance/commit_dir.py:4`<br>`lib/dan/hooks/provenance/is_commit.py:1`<br>`lib/dan/hooks/provenance/load.py:6`<br>`lib/dan/hooks/provenance/main.py:5,6,7,8,9,10,35,56`<br>`lib/dan/hooks/provenance/who.py:1,2`<br>`lib/dan/hooks/words/shell_text.py:1`<br>`teams/aimodel.toml:79,80,336,337,613,614,1090,1091,1338,1339,1407,1408,1437,1438,1446,1447,1457,1458,1502,1503,1531,1532`<br>`teams/dan.toml:468`<br>`teams/forge.toml:87`<br>`teams/ting.toml:216` | `tests/program/test_entry_points.py:16`<br>`tests/program/test_service_entries.py:97`<br>`tests/runtime/integration/test_v55_init_bundle_install.py:40,132`<br>`tests/runtime/test_provenance_backporter.py:1,11,27`<br>`tests/unit/test_provenance.py:1,10,11,12,13,39,52,62` |
| `share/claude-hooks/review-record.py` | Path entry → `dan.hooks` | `teams/dan.toml:469` | `tests/program/test_entry_points.py:17`<br>`tests/program/test_hook_entries.py:99`<br>`tests/program/test_service_entries.py:75`<br>`tests/runtime/integration/hook_wiring.json:44`<br>`tests/runtime/integration/test_zone_guard_hook_wiring.py:38,65,71`<br>`tests/runtime/integration/test_zone_guard_review_record.py:1,11,16,30,41,51,63,65,78,80,97,106,115`<br>`tests/runtime/integration/test_zone_guard_run_hook.py:25` |
| `share/claude-hooks/shell-loop-guard.py` | Path entry → `dan.hooks` | `lib/dan/hooks/shell_loop_guard/loops.py:9` | `tests/program/test_entry_points.py:17,63`<br>`tests/program/test_service_entries.py:97,102` |
| `share/claude-hooks/worktree-create.py` | Path entry → `dan.hooks` | `lib/dan/hooks/worktree/create.py:18,31,36,53,84`<br>`lib/dan/hooks/worktree/remove.py:1`<br>`lib/dan/program/warm.py:1` | `tests/program/golden/worktree-create.py.json:5`<br>`tests/program/test_child_entries.py:89`<br>`tests/program/test_entry_points.py:17`<br>`tests/program/test_hook_entries.py:37`<br>`zone/tests/validation/test_hook_worktree.py:14` |
| `share/claude-hooks/worktree-remove.py` | Path entry → `dan.hooks` | — | `tests/program/test_entry_points.py:17`<br>`tests/program/test_hook_entries.py:39`<br>`tests/program/test_service_entries.py:97` |
| `share/claude-hooks/zone-guard.py` | Path entry → `dan.hooks` | `bin/land_v55/session/doors/walls_refusals.py:8`<br>`lib/dan/hooks/snapshot.py:1,20`<br>`lib/dan/hooks/words/runner_line.py:91`<br>`lib/dan/hooks/words/strip_prefix.py:112`<br>`lib/dan/hooks/zone_guard/decide.py:24`<br>`lib/dan/hooks/zone_guard/lead_beat.py:9`<br>`lib/dan/hooks/zone_guard/log.py:8`<br>`lib/dan/hooks/zone_guard/main.py:30`<br>`lib/dan/hooks/zone_guard/orc_package_refusal.py:6`<br>`lib/dan/hooks/zone_guard/rule_text.py:7,8`<br>`lib/dan/team/sender_refusal.py:6`<br>`share/lane_walls.py:3`<br>`teams/dan.toml:495`<br>`teams/fulcrum.toml:12` | `tests/program/entry_team.py:62`<br>`tests/program/test_entry_points.py:18,56`<br>`tests/program/test_service_entries.py:93`<br>`tests/run.sh:348,351,366,370,372,440,896,922,999`<br>`tests/runtime/integration/test_v55_init_bundle_install.py:43,136`<br>`tests/runtime/integration/test_zone_guard_ccwuji_snapshot.py:14,100,113,118`<br>`tests/runtime/integration/test_zone_guard_ccwuji_verbs.py:10`<br>`tests/runtime/integration/test_zone_guard_diff_name_nul.py:14,64,69`<br>`tests/runtime/integration/test_zone_guard_docs_files.py:11`<br>`tests/runtime/integration/test_zone_guard_du_df.py:12`<br>`tests/runtime/integration/test_zone_guard_home_neutral.py:28,71`<br>`tests/runtime/integration/test_zone_guard_hook_wiring.py:49,51,53,55,57,63,70`<br>`tests/runtime/integration/test_zone_guard_idle_mode.py:11`<br>`tests/runtime/integration/test_zone_guard_jin_receipts.py:12`<br>`tests/runtime/integration/test_zone_guard_lead_heartbeat.py:11`<br>`tests/runtime/integration/test_zone_guard_orc_git.py:11`<br>`tests/runtime/integration/test_zone_guard_orc_owns.py:10`<br>`tests/runtime/integration/test_zone_guard_orc_packages.py:11`<br>`tests/runtime/integration/test_zone_guard_package_sessions.py:13`<br>`tests/runtime/integration/test_zone_guard_ref_moves.py:13`<br>`tests/runtime/integration/test_zone_guard_ref_remotes.py:14`<br>`tests/runtime/integration/test_zone_guard_ref_wrappers.py:13`<br>`tests/runtime/integration/test_zone_guard_run_hook.py:21`<br>`tests/runtime/integration/test_zone_guard_scratch_clone.py:13`<br>`tests/runtime/integration/test_zone_guard_tests_via_jin.py:10`<br>`tests/runtime/integration/test_zone_guard_workshop.py:11`<br>`tests/runtime/integration/test_zone_guard_workshop_staff.py:11`<br>`tests/runtime/integration/test_zone_guard_write_words.py:228`<br>`tests/runtime/validation/test_run_sh_real_selector_cases.py:85,86`<br>`tests/zone/conftest.py:211`<br>`tests/zone/unit/test_zone_tool_repo_scripts.py:28`<br>`v2/smoke/claude-fab/settings.json:8,19,30,42,53`<br>`v2/smoke/claude/settings.json:8,19,30,42,53`<br>`zone/tests/validation/test_hook_decisions.py:12`<br>`zone/tests/validation/test_hook_owners.py:23,26` |
| `share/codeteam_add_recheck_commit.py` | `lib/dan/review/recheck.py` | `bin/codeteam-land:277` | `tests/unit/test_codeteam_add_recheck_commit.py:3` |
| `share/codeteam_batch_causes.py` | `lib/dan/review/batches.py` | `share/codeteam_queue_batch.py:19` | `tests/unit/test_codeteam_batch_causes.py:3` |
| `share/codeteam_batch_culprits.py` | `lib/dan/review/changes.py` | `share/codeteam_batch_verdict.py:15` | `tests/unit/test_codeteam_batch_culprits.py:3` |
| `share/codeteam_batch_fix_finding.py` | Retained → W8 `dan.landing` | `share/codeteam_batch_verdict.py:16` | `tests/unit/test_codeteam_batch_fix_finding.py:7` |
| `share/codeteam_batch_landed.py` | Retained → W8 `dan.landing` | `share/codeteam_batch_verdict.py:17`<br>`share/codeteam_queue_batch.py:20` | `tests/unit/test_codeteam_batch_landed.py:7` |
| `share/codeteam_batch_name.py` | `lib/dan/review/attribution.py` | `bin/codeteam-land:313`<br>`bin/land_v55/core/recheck/apply_recheck_findings.py:2`<br>`share/codeteam_batch_fix_finding.py:22`<br>`share/codeteam_compile_folder_zone.py:7,13` | — |
| `share/codeteam_batch_owner.py` | `lib/dan/review/attribution.py` | `bin/codeteam-land:272`<br>`share/codeteam_recheck_owner.py:5,12`<br>`share/codeteam_step_zone.py:4` | `tests/unit/test_codeteam_batch_owner.py:3` |
| `share/codeteam_batch_row.py` | `lib/dan/review/recheck.py` | `bin/codeteam-land:271` | `tests/unit/test_codeteam_batch_row.py:1` |
| `share/codeteam_batch_send_back.py` | Retained → W8 `dan.landing` | `share/codeteam_batch_verdict.py:18` | `tests/unit/test_codeteam_batch_send_back.py:8` |
| `share/codeteam_batch_slow_entry.py` | `lib/dan/review/batches.py` | `share/codeteam_queue_batch.py:21` | `tests/unit/test_codeteam_batch_slow_entry.py:5` |
| `share/codeteam_batch_tree.py` | `lib/dan/review/batches.py` | `bin/codeteam-land:284` | `tests/unit/test_codeteam_batch_tree.py:3` |
| `share/codeteam_batch_verdict.py` | Retained → W8 `dan.landing` | `share/codeteam_queue_batch.py:22` | `tests/unit/test_codeteam_batch_verdict.py:6` |
| `share/codeteam_build_clock.py` | `lib/dan/timefmt/build_seconds.py` | `share/codeteam_zone_rules.py:6` | `tests/unit/test_codeteam_build_clock.py:3` |
| `share/codeteam_build_part.py` | `lib/dan/timefmt/build_seconds.py` | `share/codeteam_zone_rules.py:7` | `tests/unit/test_codeteam_build_part.py:14` |
| `share/codeteam_buildq_rules.py` | `lib/dan/buildq/rules.py` | `bin/buildq/wiring.py:21`<br>`bin/codeteam-buildq:31` | `tests/buildq/conftest.py:12`<br>`tests/buildq_program/test_entries.py:38` |
| `share/codeteam_callees_incomplete_clause.py` | `lib/dan/failures/integration.py` | `share/codeteam_batch_fix_finding.py:23`<br>`share/codeteam_integration_send_back.py:9` | `tests/unit/test_codeteam_callees_incomplete_clause.py:3` |
| `share/codeteam_cargo_folders.py` | `lib/dan/zone/workspace.py` | `share/codeteam_unscoped_reach.py:14`<br>`share/codeteam_zone_rules.py:8` | `tests/integration/conftest.py:35` |
| `share/codeteam_carried_check.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:253`<br>`bin/land_v55/core/review/remove_finished_v54_trees.py:2` | `tests/unit/test_codeteam_carried_check.py:1,11` |
| `share/codeteam_carried_order.py` | Retained → W8 `dan.landing` | `share/codeteam_carried_check.py:6` | `tests/unit/test_codeteam_carried_check.py:10,24`<br>`tests/unit/test_codeteam_carried_order.py:1,6,8,17` |
| `share/codeteam_carried_orders.py` | `lib/dan/review/carried.py` | `share/codeteam_carried_check.py:7` | `tests/unit/test_codeteam_carried_orders.py:1,8` |
| `share/codeteam_carried_refusal.py` | `lib/dan/review/carried.py` | `share/codeteam_carried_check.py:8` | `tests/unit/test_codeteam_carried_refusal.py:1,6` |
| `share/codeteam_checkout_notice.py` | Retained → W8 `dan.landing` | `share/codeteam_queue_batch.py:23` | `tests/unit/test_codeteam_checkout_notice.py:5` |
| `share/codeteam_child_command.py` | `lib/dan/zone/selection.py` | `lib/dan/zone/cmd_test_one.py:110`<br>`share/codeteam_zone_rules.py:9` | `tests/unit/test_codeteam_child_command.py:6` |
| `share/codeteam_class_pick.py` | `lib/dan/buildq/admission.py` | `share/codeteam_buildq_rules.py:5` | `tests/unit/test_codeteam_class_pick.py:5` |
| `share/codeteam_clean_settled_env.py` | `lib/dan/buildq/settlement.py` | `share/codeteam_buildq_rules.py:6` | `tests/unit/test_codeteam_clean_settled_env.py:3` |
| `share/codeteam_codegraph_complete.py` | `lib/dan/testsel/graph.py` | `bin/codeteam-land:251`<br>`share/codeteam_failing_test_callees.py:22`<br>`share/codeteam_seed_zones.py:8` | `tests/unit/test_codeteam_codegraph_complete.py:3` |
| `share/codeteam_commit_of.py` | Retained → W8 `dan.landing` | `bin/land_v55/core/validation/cmd_promote.py:11` | `tests/integration/land-v52-promote.py:115,151`<br>`tests/unit/land-v55-promote.py:45`<br>`zone/tests/integration/test_codeteam_commit_of.py:25` |
| `share/codeteam_compile_folder_zone.py` | `lib/dan/review/attribution.py` | `bin/codeteam-land:240`<br>`bin/land_v55/core/recheck/compile_step_owner.py:5,14`<br>`share/codeteam_batch_fix_finding.py:24` | `tests/unit/test_codeteam_compile_folder_zone.py:5` |
| `share/codeteam_declared_seed.py` | `lib/dan/testsel/scope.py` | `bin/codeteam-land:298` | `tests/unit/test_codeteam_declared_seed.py:3` |
| `share/codeteam_detached_wo_branches.py` | Retained → W7 `dan.runtime` | `bin/land_v55/core/validation/restart_targets.py:31`<br>`bin/land_v55/session/api_resume/branch_leftovers.py:34` | `tests/integration/test_kept_branches_detached.py:1`<br>`tests/runtime/test_kept_branches.py:96,102,104`<br>`tests/unit/detached-wo-branches.py:2,12,13`<br>`tests/unit/land-v52-restart.py:78` |
| `share/codeteam_diff_plus_lines.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:261` | `tests/unit/land-diff-plus-lines.py:9` |
| `share/codeteam_diff_ranges.py` | `lib/dan/review/changes.py` | `share/codeteam_batch_verdict.py:19` | `tests/unit/test_codeteam_diff_ranges.py:3` |
| `share/codeteam_dir_paths.py` | `lib/dan/zone/selection.py` | `lib/dan/zone/cmd_test_one.py:110`<br>`share/codeteam_zone_rules.py:10` | `tests/unit/test_codeteam_dir_paths.py:1,8` |
| `share/codeteam_disk_free.py` | `lib/dan/buildq/capacity.py` | `bin/land_v55/core/validation/remote_free_gib.py:5,11`<br>`share/codeteam_buildq_rules.py:7`<br>`v2/codeteam2/deck_ports.py:28`<br>`v2/codeteam2/program.py:85` | `zone/tests/conftest.py:3,60,71`<br>`zone/tests/integration/land-v55-setup.py:10,92,93`<br>`zone/tests/integration/test_codeteam_disk_free_real.py:3`<br>`zone/tests/test_codeteam_disk_free.py:3` |
| `share/codeteam_doc_entries.py` | `lib/dan/testsel/scope.py` | `share/codeteam_reached_roots.py:7,12` | — |
| `share/codeteam_doc_fix_message.py` | `lib/dan/review/documents.py` | `bin/codeteam-land:308` | `tests/unit/test_codeteam_doc_fix_message.py:3` |
| `share/codeteam_doc_fix_refusal.py` | `lib/dan/review/documents.py` | `bin/codeteam-land:305` | `tests/unit/test_codeteam_doc_fix_refusal.py:3` |
| `share/codeteam_doc_fix_reviewer.py` | `lib/dan/review/documents.py` | `bin/codeteam-land:304` | `tests/unit/test_codeteam_doc_fix_reviewer.py:3` |
| `share/codeteam_documents_only.py` | `lib/dan/testsel/scope.py` | `bin/codeteam-land:252` | `tests/unit/test_codeteam_documents_only.py:3` |
| `share/codeteam_entry_priority.py` | `lib/dan/review/batches.py` | `bin/codeteam-land:283` | `tests/unit/test_codeteam_entry_priority.py:3` |
| `share/codeteam_failing_test_callees.py` | Retained → W8 `dan.landing` | `share/codeteam_queue_batch.py:24` | `tests/unit/test_codeteam_failing_test_callees.py:6` |
| `share/codeteam_file_test_rows.py` | `lib/dan/failures/vitest_failures.py` | `bin/codeteam-land:302` | `tests/unit/test_codeteam_file_test_rows.py:3` |
| `share/codeteam_find_tool.py` | `lib/dan/paths/lane.py`<br>`lib/dan/program/tools.py` | `bin/codeteam-land:310`<br>`bin/land_v55/session/check_team/tool_versions.py:37`<br>`bin/land_v55/session/manifest/tool_version.py:16`<br>`lib/dan/program/hooks.py:48`<br>`share/codeteam_failing_test_callees.py:23`<br>`share/codeteam_jin_receipts_passing.py:7`<br>`share/codeteam_rit_steps.py:4` | `tests/runtime/tests/integration/conftest.py:29`<br>`zone/tests/test_codeteam_find_tool.py:5` |
| `share/codeteam_finding_holds.py` | `lib/dan/review/findings.py` | `bin/codeteam-land:254`<br>`bin/land_v55/core/validation/restart_targets.py:16`<br>`share/codeteam_program_modules.py:3` | `tests/unit/land-v52-restart.py:542`<br>`tests/unit/test_codeteam_finding_holds.py:1,6` |
| `share/codeteam_folder_kind.py` | `lib/dan/paths/moves.py` | `bin/codeteam-land:259`<br>`share/codeteam_kinds_pytest.py:23`<br>`share/codeteam_shell_kind.py:10`<br>`share/codeteam_test_moves.py:14`<br>`share/codeteam_zone_rules.py:11`<br>`zone/zone.mk:117` | `tests/unit/test_codeteam_folder_kind.py:3`<br>`tests/zone/conftest.py:22` |
| `share/codeteam_generated_crossing.py` | `lib/dan/paths/walls.py` | `bin/codeteam-land:276`<br>`lib/dan/hooks/zone_guard/generated_write.py:4`<br>`lib/dan/program/hooks.py:38` | `tests/runtime/conftest.py:1021`<br>`zone/tests/test_codeteam_generated_crossing.py:4` |
| `share/codeteam_generated_key.py` | `lib/dan/zone/workspace.py` | `bin/codeteam-land:275`<br>`lib/dan/program/hooks.py:43` | `tests/runtime/conftest.py:1020`<br>`zone/tests/test_codeteam_generated_crossing.py:5`<br>`zone/tests/test_codeteam_generated_key.py:4` |
| `share/codeteam_hang.py` | `lib/dan/timefmt/hang.py` | `lib/dan/buildq/slot/watch_build.py:2`<br>`scripts/interface/env_items.py:37`<br>`share/codeteam_buildq_rules.py:2,25`<br>`share/codeteam_hang_hang_watch.py:1,5`<br>`share/codeteam_hang_settings.py:1,5`<br>`share/codeteam_zone_rules.py:12` | `tests/buildq_program/test_slot_startup.py:71`<br>`tests/integration/land-v52-restart.py:46,51,53,152,154`<br>`tests/unit/land-v52-restart.py:84,89`<br>`tests/unit/test_codeteam_program_modules.py:20,22,41,43,44,45`<br>`zone/tests/integration/test_codeteam_hang_py39.py:34`<br>`zone/tests/test_hang_rule.py:23` |
| `share/codeteam_hang_hang_watch.py` | `lib/dan/timefmt/hang.py` | `share/codeteam_hang.py:21` | — |
| `share/codeteam_hang_settings.py` | `lib/dan/timefmt/hang.py` | `scripts/interface/env_items.py:38`<br>`share/codeteam_hang.py:21` | `zone/tests/test_hang_rule.py:30` |
| `share/codeteam_host_reservation.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:247` | `tests/integration/conftest.py:1606`<br>`tests/unit/host-reservation.py:12` |
| `share/codeteam_install_record.py` | `lib/dan/team/install.py` | `v2/codeteam2/program.py:35,36` | `v2/tests/test_team_approve_dirs.py:106,112`<br>`zone/tests/test_codeteam_install_record.py:1,5` |
| `share/codeteam_integration_send_back.py` | `lib/dan/failures/integration.py` | `bin/codeteam-land:285` | `tests/unit/test_codeteam_integration_send_back.py:3` |
| `share/codeteam_interface_blast.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:296` | `tests/unit/test_codeteam_interface_blast.py:6` |
| `share/codeteam_itest_lock.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:273`<br>`share/codeteam_recheck_at.py:5`<br>`share/codeteam_warm_itest.py:14` | `tests/unit/test_codeteam_itest_lock.py:5` |
| `share/codeteam_jin_receipts_passing.py` | `lib/dan/jin/crossing.py` | `lib/dan/hooks/zone_guard/shell_writes_outside.py:28` | `zone/tests/integration/test_codeteam_jin_receipts_passing.py:7`<br>`zone/tests/test_codeteam_jin_receipts_passing.py:6` |
| `share/codeteam_job_team.py` | `lib/dan/paths/worktree.py` | `share/codeteam_team_counts.py:10`<br>`share/codeteam_team_slot.py:16` | `tests/unit/land-v52-restart.py:545`<br>`tests/unit/test_codeteam_job_team.py:3` |
| `share/codeteam_json_paths.py` | `lib/dan/testsel/scope.py` | `bin/codeteam-land:295`<br>`share/codeteam_seed_zones.py:9` | `tests/unit/test_codeteam_json_paths.py:3` |
| `share/codeteam_keep_stage2_records.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:291`<br>`share/codeteam_record_paths.py:9` | `tests/unit/test_codeteam_keep_stage2_records.py:5` |
| `share/codeteam_kinds_mode.py` | `lib/dan/testsel/kinds.py` | `share/codeteam_zone_rules.py:15` | `tests/unit/test_codeteam_kinds_mode.py:3` |
| `share/codeteam_kinds_pytest.py` | `lib/dan/program/kinds.py` | `jin.toml:278,381`<br>`lib/dan/zone/cmd_test_one.py:70`<br>`share/codeteam_kinds_pytest_probe_unit_run.py:1,3`<br>`share/codeteam_kinds_pytest_pytest_addoption.py:1,3`<br>`share/codeteam_kinds_pytest_pytest_collection_modifyitems.py:1,3`<br>`share/codeteam_kinds_pytest_run.py:3,20`<br>`share/codeteam_kinds_pytest_select.py:1,3`<br>`share/codeteam_kinds_pytest_write_unit_nodeids.py:1,3` | `tests/unit/test_codeteam_child_command.py:16`<br>`tests/unit/test_codeteam_kinds_pytest_run.py:10`<br>`tests/unit/test_codeteam_program_modules.py:29,31`<br>`tests/zone/unit/test_zone_tool_kinds.py:65`<br>`zone/tests/integration/test_codeteam_kinds_pytest.py:75` |
| `share/codeteam_kinds_pytest_probe_unit_run.py` | `lib/dan/program/kinds.py`<br>`lib/dan/testsel/kinds.py` | `share/codeteam_kinds_pytest.py:42` | — |
| `share/codeteam_kinds_pytest_pytest_addoption.py` | `lib/dan/program/kinds.py` | `share/codeteam_kinds_pytest.py:42` | — |
| `share/codeteam_kinds_pytest_pytest_collection_modifyitems.py` | `lib/dan/program/kinds.py` | `share/codeteam_kinds_pytest.py:42` | — |
| `share/codeteam_kinds_pytest_run.py` | `lib/dan/zone/selection.py` | `share/codeteam_child_command.py:15` | `tests/unit/test_codeteam_kinds_pytest_run.py:6` |
| `share/codeteam_kinds_pytest_select.py` | `lib/dan/program/kinds.py`<br>`lib/dan/testsel/kinds.py` | `bin/land_v55/core/queue/unit_plan.py:7`<br>`share/codeteam_kinds_pytest.py:42`<br>`share/lane_leg_no_run.py:6` | — |
| `share/codeteam_kinds_pytest_write_unit_nodeids.py` | `lib/dan/program/kinds.py` | `share/codeteam_kinds_pytest.py:42` | — |
| `share/codeteam_kinds_switch.py` | `lib/dan/testsel/kinds.py` | `bin/codeteam-land:267` | `tests/unit/kinds-switch.py:8` |
| `share/codeteam_land_one.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:287` | `tests/unit/test_codeteam_land_one.py:8` |
| `share/codeteam_launchd.py` | `lib/dan/adapters/launchd.py`<br>`lib/dan/program/services.py`<br>`lib/dan/model/jobs.py`<br>`lib/dan/model/queue.py` | `bin/codeteam-land:242`<br>`bin/land_v55/core/runners/cmd_service.py:3,4,75,84`<br>`bin/land_v55/core/runners/launchd_reinstall.py:5`<br>`bin/land_v55/core/validation/restart_targets.py:25,30`<br>`share/codeteam_launchd_bootstrap.py:1,3`<br>`share/codeteam_launchd_launchctl.py:1,3`<br>`share/codeteam_launchd_old_job_installed.py:1,5`<br>`share/codeteam_launchd_old_job_present.py:1,5`<br>`share/codeteam_launchd_old_label.py:1,3`<br>`share/codeteam_launchd_reinstall.py:1,5`<br>`share/codeteam_launchd_retire_old_label.py:1,5`<br>`share/codeteam_launchd_wait_for_bootout.py:1,3`<br>`v2/codeteam2/herdr/herdr_ensure_server.py:15,51,85,108` | `tests/unit/land-v52-restart.py:86`<br>`tests/unit/land-v52-service.py:48,49,121,122,137,143,150,151,160,161`<br>`tests/unit/test_codeteam_program_modules.py:26,28`<br>`v2/tests/test_herdr.py:216`<br>`zone/tests/test_launchd.py:25` |
| `share/codeteam_launchd_bootstrap.py` | `lib/dan/adapters/launchd.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_launchd_launchctl.py` | `lib/dan/adapters/launchd.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_launchd_old_job_installed.py` | `lib/dan/adapters/launchd.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_launchd_old_job_present.py` | `lib/dan/adapters/launchd.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_launchd_old_label.py` | `lib/dan/model/jobs.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_launchd_old_prefix_labels.py` | `lib/dan/adapters/launchd.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_launchd_reinstall.py` | `lib/dan/adapters/launchd.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_launchd_retire_old_label.py` | `lib/dan/adapters/launchd.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_launchd_wait_for_bootout.py` | `lib/dan/adapters/launchd.py` | `share/codeteam_launchd.py:40` | — |
| `share/codeteam_lock_reach.py` | `lib/dan/testsel/cargo.py` | `share/codeteam_unscoped_reach.py:15` | `tests/unit/lock-reach.py:9` |
| `share/codeteam_loose_owned_tests.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:269` | `tests/unit/test_loose_owned_tests.py:1,8` |
| `share/codeteam_mail_route.py` | `lib/dan/team/mail_route.py`<br>`lib/dan/program/mail.py` | `bin/codeteam-mail-forward:6`<br>`bin/land_v55/session/say/cmd_say.py:7,8,9`<br>`lib/dan/cli/resolve_and_route_away.py:12`<br>`v2/codeteam2/command_ports.py:33` | `tests/runtime/integration/test_v55_say_link_forward.py:23,24`<br>`tests/runtime/integration/test_v55_say_types.py:9`<br>`tests/runtime/run-setup.sh:29`<br>`tests/unit/test_codeteam_mail_route.py:1,34`<br>`v2/tests/integration/test_say_bare_name.py:33,47` |
| `share/codeteam_merged_base.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:262` | `tests/integration/land-own-base-criss-cross.py:74`<br>`tests/unit/land-merged-base.py:9` |
| `share/codeteam_merged_landing.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:263` | `tests/unit/test_codeteam_merged_landing.py:6` |
| `share/codeteam_move_doc_fix_tip.py` | `lib/dan/review/documents.py` | `bin/codeteam-land:307` | `tests/unit/test_codeteam_move_doc_fix_tip.py:5` |
| `share/codeteam_moved_line.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:288`<br>`share/codeteam_land_one.py:14` | `tests/unit/test_codeteam_land_one.py:9` |
| `share/codeteam_nested_crate.py` | Removed with its fixture and test | — | `tests/integration/conftest.py:429` |
| `share/codeteam_newest_write.py` | `lib/dan/buildq/artifacts.py` | `share/codeteam_prune_reused.py:15`<br>`share/codeteam_stale_copies.py:8`<br>`share/codeteam_stale_target.py:14` | `tests/unit/newest-write.py:12,13,58` |
| `share/codeteam_open_test_findings.py` | `lib/dan/review/findings.py` | `bin/codeteam-land:274`<br>`share/codeteam_batch_fix_finding.py:25` | `tests/unit/test_codeteam_open_test_findings.py:3` |
| `share/codeteam_order_trees.py` | `lib/dan/buildq/artifacts.py` | `share/codeteam_buildq_rules.py:9`<br>`share/codeteam_stale_target.py:15` | `tests/unit/order-trees.py:11`<br>`tests/unit/stale-targets.py:18,20` |
| `share/codeteam_owe_test_moves.py` | `lib/dan/paths/moves.py` | `bin/codeteam-land:312` | `tests/unit/test_codeteam_owe_test_moves.py:3` |
| `share/codeteam_own_plus.py` | `lib/dan/review/changes.py` | `bin/codeteam-land:297` | `tests/unit/test_codeteam_own_plus.py:3` |
| `share/codeteam_pid_alive.py` | `lib/dan/adapters/proc.py` | `bin/codeteam-land:309`<br>`bin/land_v55/core/validation/stage_alive.py:1`<br>`bin/land_v55/session/rt/alive.py:10`<br>`bin/land_v55/session/watch/cmd_watch.py:38` | `tests/runtime/tests/unit/test_rt_alive.py:17,19`<br>`zone/tests/integration/test_codeteam_pid_alive.py:10,11,29,67` |
| `share/codeteam_pool_admits.py` | `lib/dan/buildq/admission.py` | `share/codeteam_buildq_rules.py:10`<br>`share/codeteam_class_pick.py:9` | `tests/unit/test_codeteam_pool_admits.py:6` |
| `share/codeteam_program_modules.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:199,243`<br>`bin/land_v55/core/validation/after_promote.py:18`<br>`bin/land_v55/core/validation/move_live_checkout.py:101`<br>`bin/land_v55/core/validation/restart_targets.py:3,4,37,41` | `tests/unit/land-v52-restart.py:175`<br>`tests/unit/test_codeteam_program_modules.py:5` |
| `share/codeteam_prune_reused.py` | `lib/dan/buildq/prune.py` | `share/codeteam_buildq_rules.py:11` | `tests/integration/conftest.py:1549`<br>`zone/tests/integration/test_codeteam_prune_reused.py:7` |
| `share/codeteam_queue_batch.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:286`<br>`bin/land_v55/core/validation/running_batch_wos.py:5` | `tests/unit/land-v55-bounce-on-main.py:2`<br>`tests/unit/test_codeteam_batch_queue_skipped.py:3`<br>`tests/unit/test_codeteam_failure_frames.py:22`<br>`tests/unit/test_codeteam_queue_batch.py:7,8,112,115` |
| `share/codeteam_reached_roots.py` | `lib/dan/testsel/scope.py` | `bin/codeteam-land:255`<br>`share/codeteam_doc_entries.py:4` | `tests/unit/reached-roots.py:7` |
| `share/codeteam_reached_zone_steps.py` | `lib/dan/testsel/kinds.py` | `share/codeteam_zone_steps.py:13` | `tests/unit/reached-zone-steps.py:7` |
| `share/codeteam_reaching_tests.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:256`<br>`bin/land_v55/code_read_view.py:10,13` | `tests/integration/conftest.py:437`<br>`tests/unit/test_codeteam_reaching_tests.py:6` |
| `share/codeteam_ready_batch.py` | `lib/dan/review/batches.py` | `bin/codeteam-land:282` | `tests/unit/test_codeteam_ready_batch.py:3` |
| `share/codeteam_recheck_at.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:281` | `tests/unit/test_codeteam_recheck_at.py:5` |
| `share/codeteam_recheck_batch.py` | `lib/dan/review/recheck.py` | `bin/codeteam-land:270`<br>`share/codeteam_batch_row.py:4` | `tests/unit/test_codeteam_recheck_batch.py:3` |
| `share/codeteam_recheck_owner.py` | `lib/dan/review/attribution.py` | `bin/codeteam-land:279` | `tests/unit/test_codeteam_recheck_owner.py:1` |
| `share/codeteam_recheck_slow_report.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:280` | `tests/unit/test_codeteam_recheck_slow_report.py:6` |
| `share/codeteam_recheck_slow_source.py` | `lib/dan/review/recheck.py` | `share/codeteam_recheck_slow_report.py:11` | `tests/unit/test_codeteam_recheck_slow_source.py:1` |
| `share/codeteam_record_paths.py` | `lib/dan/testsel/records.py` | `bin/codeteam-land:292`<br>`lib/dan/zone/print_done.py:27` | `tests/unit/test_codeteam_record_paths.py:3` |
| `share/codeteam_refresh_lanes.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:324`<br>`bin/land_v55/core/validation/refresh_team_lanes.py:6,7` | `tests/unit/land-v52-restart.py:138,556,573,590`<br>`tests/unit/refresh-lanes.py:11` |
| `share/codeteam_refusal_cause.py` | `lib/dan/review/attribution.py` | `bin/codeteam-land:314`<br>`bin/land_v55/core/recheck/apply_recheck_findings.py:2`<br>`share/codeteam_batch_fix_finding.py:26` | `tests/unit/test_codeteam_batch_refusal_cause.py:3` |
| `share/codeteam_rit_command.py` | `lib/dan/testsel/kinds.py` | `share/codeteam_rit_steps.py:5` | `tests/integration/rit-selector-export.py:10`<br>`tests/unit/rit-command.py:7` |
| `share/codeteam_rit_roots.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:257` | `tests/runtime/picks.py:8`<br>`tests/unit/rit-roots.py:9` |
| `share/codeteam_rit_steps.py` | Retained → W8 `dan.landing` | `bin/land_v55/core/queue/zone_test_prefixes.py:3`<br>`share/codeteam_zone_steps.py:14` | `tests/unit/test_codeteam_test_zone_fakes.py:10` |
| `share/codeteam_run_union.py` | `lib/dan/timefmt/intervals.py` | `share/codeteam_test_run_s.py:8` | `tests/unit/test_codeteam_run_union.py:3` |
| `share/codeteam_runner_down.py` | `lib/dan/buildq/settlement.py` | `lib/dan/patrol/queue_refusals.py:5`<br>`share/codeteam_buildq_rules.py:12` | `tests/unit/runner-down-note.py:9` |
| `share/codeteam_runner_jobs.py` | `lib/dan/buildq/settlement.py`<br>`lib/dan/model/jobs.py` | `bin/codeteam-land:244`<br>`bin/land_v55/core/runners/cmd_service.py:3,5,49,84`<br>`bin/land_v55/core/runners/plist_path.py:3,4,10`<br>`bin/land_v55/core/runners/service_jobs.py:3,4,10,11,12`<br>`bin/land_v55/core/validation/request_runner_restarts.py:3,4,9,12`<br>`bin/land_v55/core/validation/restart_targets.py:18,27,30`<br>`bin/land_v55/core/validation/runner_restart.py:3,4,18`<br>`bin/land_v55/session/api_resume/run_elsewhere.py:21`<br>`bin/land_v55/session/check_team/runner_checks.py:8`<br>`share/codeteam_launchd.py:22,34`<br>`v2/codeteam2/helpers/seat_of_sid.py:16`<br>`v2/codeteam2/herdr/herdr_ensure_server.py:16`<br>`v2/codeteam2/herdr/launchd_label.py:8,12` | `tests/unit/cron-run-elsewhere.py:17`<br>`tests/unit/land-check-team-labels.py:10`<br>`tests/unit/land-check-team.py:19`<br>`tests/unit/land-v52-restart.py:59,87,119,137,201,213,231,281,593`<br>`tests/unit/test_codeteam_runner_jobs.py:1,8`<br>`zone/tests/fake-launchctl:6`<br>`zone/tests/integration/test_promote_restarts.py:5` |
| `share/codeteam_seed_zones.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:299` | `tests/unit/test_codeteam_seed_zones.py:7` |
| `share/codeteam_serial_results.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:294` | `tests/unit/test_codeteam_serial_results.py:3` |
| `share/codeteam_settled_env.py` | `lib/dan/buildq/settlement.py` | `bin/buildq/slot/wiring.py:54`<br>`share/codeteam_buildq_rules.py:13`<br>`share/codeteam_clean_settled_env.py:8`<br>`share/codeteam_zone_rules.py:17` | `tests/unit/test_codeteam_settled_env.py:5` |
| `share/codeteam_shell_gate.py` | `lib/dan/zone/selection.py` | `share/codeteam_zone_rules.py:18` | `tests/unit/test_codeteam_shell_gate.py:5` |
| `share/codeteam_shell_kind.py` | `lib/dan/zone/selection.py` | `share/codeteam_shell_gate.py:9` | `tests/unit/test_codeteam_shell_kind.py:3` |
| `share/codeteam_slow_drop.py` | `lib/dan/review/findings.py` | `bin/codeteam-land:264` | `tests/unit/land-slow-drop.py:10` |
| `share/codeteam_slow_repeat.py` | `lib/dan/review/findings.py` | `bin/codeteam-land:265` | `tests/unit/slow-repeat.py:9` |
| `share/codeteam_source_mtimes.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:306` | `zone/tests/integration/test_codeteam_source_mtimes.py:5` |
| `share/codeteam_stale_copies.py` | `lib/dan/buildq/artifacts.py` | `share/codeteam_prune_reused.py:16` | `tests/unit/stale-copies.py:11` |
| `share/codeteam_stale_index_lock.py` | Retained → W6a `dan.wujiflow` | `share/codeteam_ccwuji.py:13` | `zone/tests/test_codeteam_stale_index_lock.py:17` |
| `share/codeteam_stale_target.py` | `lib/dan/buildq/targets.py` | `share/codeteam_buildq_rules.py:14` | `tests/unit/stale-targets.py:21`<br>`zone/tests/integration/test_codeteam_stale_targets_disk.py:11` |
| `share/codeteam_startable.py` | `lib/dan/paths/worktree.py` | `lib/dan/buildq/runner/hold_reason.py:2`<br>`lib/dan/buildq/runner/runner_start.py:64`<br>`share/codeteam_buildq_rules.py:15` | `tests/unit/test_codeteam_startable.py:3` |
| `share/codeteam_step_failed.py` | `lib/dan/failures/integration.py` | `share/codeteam_batch_fix_finding.py:27`<br>`share/codeteam_batch_send_back.py:13`<br>`share/codeteam_batch_verdict.py:20`<br>`share/codeteam_integration_send_back.py:11`<br>`share/codeteam_queue_batch.py:26` | — |
| `share/codeteam_step_timing.py` | `lib/dan/timefmt/build_seconds.py` | `bin/codeteam-land:245`<br>`bin/land_v55/core/landing/step_results.py:2,5,6,37` | `tests/unit/test_codeteam_step_timing.py:15` |
| `share/codeteam_step_zone.py` | `lib/dan/review/attribution.py` | `bin/codeteam-land:278`<br>`share/codeteam_batch_fix_finding.py:28` | `tests/unit/test_codeteam_step_zone.py:3` |
| `share/codeteam_sync_lanes.py` | Retained → W7 `dan.runtime` | `bin/land_v55/session/main/main.py:188,189` | — |
| `share/codeteam_team_counts.py` | `lib/dan/buildq/admission.py` | `share/codeteam_buildq_rules.py:16` | `tests/unit/test_codeteam_team_counts.py:3` |
| `share/codeteam_team_slot.py` | `lib/dan/buildq/admission.py` | `share/codeteam_buildq_rules.py:17` | `tests/unit/land-v52-restart.py:544`<br>`tests/unit/test_codeteam_team_slot.py:3` |
| `share/codeteam_term_handlers.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:290` | `tests/unit/test_codeteam_term_handlers.py:7` |
| `share/codeteam_test_moves.py` | `lib/dan/paths/moves.py` | `bin/codeteam-land:311` | `tests/unit/test_codeteam_test_moves.py:3` |
| `share/codeteam_test_run_s.py` | `lib/dan/timefmt/intervals.py` | `bin/codeteam-land:293` | `tests/unit/test_codeteam_step_run_build.py:13`<br>`tests/unit/test_codeteam_test_run_s.py:3` |
| `share/codeteam_tm.py` | Retained → W7 `dan.runtime` | `bin/codeteam-land:246`<br>`bin/land_v55/core/recheck/itest_checkout.py:16`<br>`bin/land_v55/core/validation/install_land_check.py:9`<br>`bin/land_v55/core/validation/restart_targets.py:15`<br>`bin/land_v55/core/wo_trees/wo_cut_git.py:15`<br>`bin/land_v55/ensure_ccwuji_repo.py:33`<br>`bin/land_v55/ensure_zone_folder.py:71`<br>`bin/land_v55/integration_folder.py:17`<br>`bin/land_v55/session/api_resume/tm_exclude_team.py:9,11,12`<br>`bin/land_v55/session/main/main.py:188`<br>`bin/land_v55/wo_cut_folder.py:65`<br>`share/codeteam_program_modules.py:3`<br>`share/codeteam_tm_api.py:1,3,6`<br>`share/codeteam_tm_build_dirs.py:1,4`<br>`share/codeteam_tm_exclude.py:1,4`<br>`share/codeteam_tm_exclude_team.py:1,4`<br>`share/codeteam_tm_mark.py:1,4`<br>`share/codeteam_tm_team_paths.py:1,4` | `tests/integration/conftest.py:1829`<br>`tests/integration/land-queue-batch.py:75`<br>`tests/integration/land-queue-priority.py:89`<br>`tests/integration/tm-exclusions.py:39`<br>`tests/unit/land-v52-fixes.py:121`<br>`tests/unit/land-v52-restart.py:543`<br>`tests/unit/land-v55-ccwuji-layer.py:81,130`<br>`tests/unit/land-v55-ensure_zone_folder.py:76`<br>`tests/unit/land-v55-integration_folder.py:37`<br>`tests/unit/land-v55-orc.py:256`<br>`tests/unit/land-v55-setup.py:92`<br>`tests/unit/land-v55-wo_cut_folder.py:57`<br>`tests/unit/test_codeteam_program_modules.py:23,25,38,40`<br>`zone/tests/integration/land-itest-readd.py:71`<br>`zone/tests/integration/land-v55-ccwuji-layer-real.py:73,74`<br>`zone/tests/integration/land-v55-prepare.py:39`<br>`zone/tests/integration/test_land_v55_folder_seed.py:41` |
| `share/codeteam_tm_api.py` | `share/codeteam_tm.py` | `share/codeteam_tm.py:46,54` | — |
| `share/codeteam_tm_build_dirs.py` | `share/codeteam_tm.py` | `share/codeteam_tm.py:54` | — |
| `share/codeteam_tm_exclude.py` | `share/codeteam_tm.py` | `share/codeteam_tm.py:54` | — |
| `share/codeteam_tm_exclude_team.py` | `share/codeteam_tm.py` | `share/codeteam_tm.py:54` | — |
| `share/codeteam_tm_mark.py` | `share/codeteam_tm.py` | `share/codeteam_tm.py:54` | — |
| `share/codeteam_tm_team_paths.py` | `share/codeteam_tm.py` | `share/codeteam_tm.py:54` | — |
| `share/codeteam_tmux_terminal_start.py` | Retained → W7 `dan.runtime` | `bin/land_v55/session/launch/tmux_add.py:8,12` | `tests/integration/test_tmux_add_terminal.py:1`<br>`tests/runtime/test_tmux_add.py:2,40`<br>`tests/unit/test_codeteam_program_modules.py:39`<br>`tests/unit/test_codeteam_tmux_terminal_start.py:1,9` |
| `share/codeteam_tree_busy.py` | `lib/dan/paths/worktree.py` | `share/codeteam_buildq_rules.py:18`<br>`share/codeteam_startable.py:6,13`<br>`share/codeteam_zone_rules.py:19` | `tests/unit/test_codeteam_startable.py:4` |
| `share/codeteam_unit_record_refusal.py` | `lib/dan/testsel/records.py` | `bin/codeteam-land:268` | `tests/unit/unit-record-refusal.py:8` |
| `share/codeteam_unlanded_commits.py` | Retained → W8 `dan.landing` | `bin/land_v55/core/review/remove_finished_v54_trees.py:2,4`<br>`share/codeteam_carried_order.py:5` | `tests/integration/test_codeteam_unlanded_commits.py:1,16` |
| `share/codeteam_unscoped_reach.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:266` | `tests/integration/conftest.py:146`<br>`tests/unit/reached-unscoped.py:11` |
| `share/codeteam_validation_log.py` | `lib/dan/review/findings.py` | `bin/codeteam-land:303` | `tests/unit/test_codeteam_validation_log.py:3` |
| `share/codeteam_walls_owns.py` | `lib/dan/paths/lane.py` | `bin/land_v55/session/roles/render_roles.py:107` | `tests/unit/test_codeteam_walls_owns.py:6` |
| `share/codeteam_warm_itest.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:289` | `tests/unit/test_codeteam_warm_itest.py:7` |
| `share/codeteam_zone_rules.py` | `lib/dan/program/zone_rules.py` | `lib/dan/contracts/program/zone.py:14`<br>`lib/dan/program/zone.py:32` | `tests/buildq/scenarios/test_zone_clients.py:18`<br>`tests/zone/conftest.py:230` |
| `share/codeteam_zone_steps.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:260`<br>`bin/land_v55/code_read_view.py:10` | `tests/unit/test_codeteam_test_zone_fakes.py:9,47`<br>`tests/unit/test_codeteam_zone_steps.py:1,8` |
| `share/lane_branch_head.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:315`<br>`bin/land_v55/core/queue/checked_members.py:12`<br>`bin/land_v55/core/recheck/advance_queue.py:34`<br>`bin/land_v55/core/review/cleanup_landing.py:5`<br>`bin/land_v55/core/review/land_entry.py:13`<br>`share/codeteam_land_one.py:7`<br>`share/codeteam_moved_line.py:2,9`<br>`share/lane_entry_moved.py:11` | `tests/unit/land-removal-units-unit.py:195`<br>`tests/unit/land-v55-bounce-on-main.py:105`<br>`tests/unit/test_codeteam_land_one.py:50,95,116`<br>`zone/tests/integration/land-moved-tip.py:55,156`<br>`zone/tests/integration/land-v52-sets-queued.py:33`<br>`zone/tests/integration/test_lane_branch_head.py:7,17,18` |
| `share/lane_cleanup_landing.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:316`<br>`bin/land_v55/core/review/cleanup_landing.py:5`<br>`share/lane_moved_tips.py:6` | `tests/unit/test_lane_cleanup_landing.py:10,27` |
| `share/lane_count_lines.py` | `lib/dan/failures/runs.py` | `lib/dan/contracts/zone.py:28`<br>`lib/dan/ports/zone.py:37`<br>`lib/dan/zone/write_run_record.py:38`<br>`share/codeteam_zone_rules.py:20,41` | `tests/unit/land-v55-split.py:24`<br>`tests/unit/test_lane_count_lines.py:23,24,40,41` |
| `share/lane_entry_moved.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:317`<br>`bin/land_v55/core/queue/checked_members.py:12`<br>`share/codeteam_land_one.py:6`<br>`share/codeteam_moved_line.py:2,9`<br>`share/lane_hold_moved.py:15,24` | `tests/unit/test_codeteam_land_one.py:50,92,94,106,115,122`<br>`tests/unit/test_lane_entry_moved.py:1,7,26` |
| `share/lane_entry_refused.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:320`<br>`bin/land_v55/core/review/land_entry.py:10` | `tests/unit/test_lane_entry_refused.py:1,5,16,23,30,31` |
| `share/lane_hold_moved.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:318`<br>`bin/land_v55/core/recheck/advance_queue.py:33`<br>`bin/land_v55/core/review/land_entry.py:13`<br>`share/codeteam_batch_landed.py:9,28`<br>`share/lane_entry_refused.py:4` | `zone/tests/integration/land-moved-tip.py:77`<br>`zone/tests/integration/test_lane_hold_moved.py:1,10,35,66` |
| `share/lane_hold_moved_owed.py` | Retained → W8 `dan.landing` | `bin/codeteam-land:319`<br>`bin/land_v55/core/recheck/advance_queue.py:6,33` | `tests/unit/test_lane_hold_moved_owed.py:1,5,22,33`<br>`zone/tests/integration/test_land_v55_advance_queue_retry_gates.py:27` |
| `share/lane_leg_no_run.py` | `lib/dan/failures/runs.py` | `lib/dan/ports/zone.py:43`<br>`lib/dan/zone/run_planned.py:16,134`<br>`share/codeteam_zone_rules.py:21,45`<br>`share/lane_leg_ran.py:6` | — |
| `share/lane_leg_ran.py` | `lib/dan/failures/runs.py` | `lib/dan/ports/zone.py:42`<br>`lib/dan/zone/run_planned.py:15,133`<br>`share/codeteam_zone_rules.py:22,44`<br>`share/lane_ran_no_tests.py:5` | `tests/unit/test_lane_leg_ran.py:5,19` |
| `share/lane_moved_tips.py` | `lib/dan/review/changes.py` | `share/lane_entry_moved.py:5,12` | `tests/unit/test_lane_moved_tips.py:5,21` |
| `share/lane_own_owns.py` | `lib/dan/hooks/zone_guard/ownership.py` | `lib/dan/hooks/session.py:119,120,121`<br>`lib/dan/hooks/zone_guard/lane_rule.py:9`<br>`lib/dan/hooks/zone_guard/ownership.py:49` | `tests/runtime/conftest.py:613`<br>`tests/unit/lane-own-owns.py:11,47`<br>`tests/unit/test_lane_own_owns.py:1,4,11` |
| `share/lane_ran_no_tests.py` | `lib/dan/failures/runs.py` | `lib/dan/ports/zone.py:38`<br>`lib/dan/zone/cargo_filtered_none.py:16,29`<br>`lib/dan/zone/cmd_test_run.py:91,243`<br>`share/codeteam_zone_rules.py:23,42`<br>`share/lane_leg_ran.py:4,8,13`<br>`share/lane_shows_ran.py:3` | `tests/unit/test_lane_ran_no_tests.py:5,60` |
| `share/lane_rel_path.py` | `lib/dan/paths/lane.py` | `lib/dan/contracts/zone.py:16`<br>`lib/dan/ports/zone.py:39`<br>`lib/dan/zone/_failed_test_files.py:10,22,24,26`<br>`lib/dan/zone/grant_key.py:13,14,20`<br>`lib/dan/zone/lane_failures_gone.py:17`<br>`lib/dan/zone/lane_whole_unlocked.py:28,31,44`<br>`lib/dan/zone/whole_rerun_clears.py:14,53`<br>`share/codeteam_zone_rules.py:24,53`<br>`share/lane_tail_paths.py:2,6,11,15,16` | `tests/unit/test_lane_rel_path.py:3,15,23` |
| `share/lane_review_features.py` | `lib/dan/review/findings.py` | `bin/codeteam-land:322`<br>`bin/land_v55/core/review/cmd_finding.py:31` | `tests/unit/test_lane_review_features.py:1,5,24` |
| `share/lane_shows_ran.py` | `lib/dan/failures/runs.py` | `lib/dan/ports/zone.py:40`<br>`lib/dan/zone/cargo_filtered_none.py:15,26`<br>`lib/dan/zone/group_ran_none.py:44,63`<br>`share/codeteam_zone_rules.py:25,43`<br>`share/lane_ran_no_tests.py:8,14,49` | `tests/unit/test_lane_ran_no_tests.py:71,72` |
| `share/lane_tail_paths.py` | `lib/dan/paths/lane.py` | `lib/dan/ports/zone.py:41`<br>`lib/dan/zone/lane_whole_unlocked.py:44`<br>`lib/dan/zone/whole_rerun_clears.py:59`<br>`share/codeteam_zone_rules.py:26,54` | `tests/unit/test_lane_tail_paths.py:3,12` |
| `share/lane_walls.py` | `lib/dan/paths/walls.py`<br>`lib/dan/hooks/zone_guard/ownership.py`<br>`lib/dan/program/walls.py` | `bin/land_v55/clean_integration_folder.py:9,12,13,16`<br>`bin/land_v55/core/docs_pass/guard_walls.py:4,13,16`<br>`bin/land_v55/core/queue/outside_walls.py:30,31`<br>`bin/land_v55/core/validation/restart_targets.py:28,29`<br>`bin/land_v55/session/doors/cmd_push_up.py:21,23`<br>`bin/land_v55/session/doors/walls_refusals.py:8,11,16,18,21,23`<br>`lib/dan/hooks/zone_guard/lane_rule.py:5`<br>`lib/dan/hooks/zone_guard/mode_start.py:19`<br>`lib/dan/hooks/zone_guard/orc_package_refusal.py:19,41,86,92,93`<br>`lib/dan/hooks/zone_guard/rule_text.py:6`<br>`lib/dan/hooks/zone_guard/shell_writes_outside.py:14`<br>`lib/dan/hooks/zone_guard/workshop_refusal.py:22`<br>`share/codeteam_generated_crossing.py:7,20`<br>`teams/dan.toml:621` | `tests/integration/test_guard_push_up_real_walls.py:1`<br>`tests/integration/test_orc_package_refusal_real_walls.py:1`<br>`tests/integration/test_push_up_zone_interfaces.py:1`<br>`tests/run.sh:345,346,349,350,361,364,366,376,501,515,675,737,804,806,856,857,864,865,875,876,877,878,880,881,896,897,909,914,915,938,947,950,992,997,998,1004,1005`<br>`tests/runtime/conftest.py:613`<br>`tests/runtime/integration/test_orc_package_refusal_copied_hooks.py:25,26`<br>`tests/runtime/integration/test_orc_package_refusal_folders.py:30,57`<br>`tests/runtime/integration/test_promote_body.py:17,27`<br>`tests/runtime/integration/test_push_up_squash_body.py:18,28`<br>`tests/runtime/test_walls_refusals.py:15,23,27,32,46,56,89`<br>`tests/unit/land-v55-split.py:21`<br>`tests/unit/land-wall-lockfiles.py:2`<br>`tests/unit/test_lane_load_walls.py:5,9,11`<br>`tests/unit/test_lane_path_matches.py:8,12`<br>`tests/unit/test_lane_walls_in_area.py:3`<br>`tests/unit/test_lane_walls_in_g1_zone.py:3`<br>`zone/tests/integration/test_land_guard_walls.py:6`<br>`zone/tests/lane-walls.sh:2,25,409,410,425,426,511,519`<br>`zone/tests/test_codeteam_generated_crossing.py:6` |

## Landing entry and namespace

`bin/codeteam-land:235–236` inserts its own share and lib folders on both sides, with lib first. The entry loads `bin/land_v55/core/__init__.py` by spec and calls `load(globals())`. Its lines 42–50 execute each section’s ORDER and then compile and execute its files in the entry namespace. The separate v55 binder in `bin/land_v55/__init__.py:126` loads modules by path with a live host namespace. The table follows the entry’s original imports into those fragments. Line numbers refer to the respective trees. The usage column includes reads of the original bindings and host attributes. It excludes the separate session namespace. A blank usage means the binding is only an import or is read indirectly.

| Entry before | Entry after | Original symbol reads under bin/land_v55 |
| --- | --- | --- |
| `240 import codeteam_compile_folder_zone` | `240 import dan.review.attribution as codeteam_compile_folder_zone` | `core/recheck/compile_step_owner.py:14` |
| `242 import codeteam_launchd` | `242 from dan.program import services` | `core/runners/cmd_service.py:75,84`<br>`core/runners/launchd_reinstall.py:5` |
| `243 import codeteam_program_modules` | `243 import codeteam_program_modules` | `core/validation/after_promote.py:18`<br>`core/validation/move_live_checkout.py:101`<br>`core/validation/restart_targets.py:37,41` |
| `244 import codeteam_runner_jobs` | `244–246 runner_labels and runner_jobs bound with LocalFiles` | `core/runners/cmd_service.py:49,84`<br>`core/runners/plist_path.py:10`<br>`core/runners/service_jobs.py:10,11,12`<br>`core/validation/request_runner_restarts.py:12`<br>`core/validation/runner_restart.py:18` |
| `245 import codeteam_step_timing` | `247 import dan.timefmt.build_seconds as codeteam_step_timing` | `core/landing/step_results.py:37` |
| `246 import codeteam_tm` | `248 import codeteam_tm` | `core/recheck/itest_checkout.py:16`<br>`core/validation/install_land_check.py:9`<br>`core/wo_trees/wo_cut_git.py:15`<br>`ensure_ccwuji_repo.py:33`<br>`ensure_zone_folder.py:71`<br>`integration_folder.py:17`<br>`wo_cut_folder.py:65` |
| `247 from codeteam_host_reservation import HostReservation` | `249 from codeteam_host_reservation import HostReservation` | `core/validation/cmd_host_release.py:4`<br>`core/validation/cmd_host_reserve.py:9`<br>`core/validation/host_reserved.py:9` |
| `251 from codeteam_codegraph_complete import codegraph_complete` | `253 from dan.testsel.graph import codegraph_complete` | `failing_test_callees.py:26` |
| `252 from codeteam_documents_only import documents_only` | `254 from dan.testsel.scope import documents_only` | `core/comment_only/reach.py:40` |
| `253 from codeteam_carried_check import carried_check` | `255 from codeteam_carried_check import carried_check` | `core/queue/checked_members.py:51` |
| `254 from codeteam_finding_holds import finding_holds` | `256 from dan.review.findings import finding_holds` | `core/review/accept_stage3.py:6`<br>`core/review/held_for_verdict.py:6`<br>`core/review/open_holding_findings.py:7`<br>`core/review/verdict_findings.py:6` |
| `255 from codeteam_reached_roots import doc_entries, reached_roots` | `257 from dan.testsel.scope import doc_entries, reached_roots` | `core/landing/def_test_folders.py:68,69` |
| `256 from codeteam_reaching_tests import reaching_tests` | `258 from codeteam_reaching_tests import reaching_tests` | `core/queue/repo_test_steps.py:14`<br>`touches_test.py:19` |
| `257 from codeteam_rit_roots import rit_roots` | `259 from codeteam_rit_roots import rit_roots` | `core/recheck/recheck_steps.py:17`<br>`g7_commands.py:91` |
| `259 from codeteam_folder_kind import folder_kind` | `261 from dan.paths.moves import folder_kind` | `unchanged_since_pass.py:21`<br>`zone_zit_steps.py:20` |
| `260 from codeteam_zone_steps import zone_steps` | `262 from codeteam_zone_steps import zone_steps` | `core/recheck/recheck_steps.py:16`<br>`g7_commands.py:89` |
| `261 from codeteam_diff_plus_lines import diff_plus_lines` | `263 from codeteam_diff_plus_lines import diff_plus_lines` | `core/interface_changes/interface_changes.py:22` |
| `262 from codeteam_merged_base import merged_base` | `264 from codeteam_merged_base import merged_base` | `core/review/own_base.py:21` |
| `263 from codeteam_merged_landing import merged_landing` | `265 from codeteam_merged_landing import merged_landing` | `core/review/intervening_landings.py:17` |
| `264 from codeteam_slow_drop import drop_slow` | `266 from dan.review.findings import drop_slow` | `core/review/cmd_finding_drop.py:9` |
| `265 from codeteam_slow_repeat import REPEAT_HOURS, reported_repeat` | `267 from dan.review.findings import REPEAT_HOURS, reported_repeat` | `core/queue/open_slow_followup.py:14`<br>`core/queue/report_slow_tests.py:23` |
| `266 from codeteam_unscoped_reach import unscoped_reach` | `268 from codeteam_unscoped_reach import unscoped_reach` | `core/comment_only/reach.py:75` |
| `267 from codeteam_kinds_switch import kinds_by_name` | `269 from dan.testsel.kinds import kinds_by_name` | `core/queue/check_integration.py:18`<br>`core/queue/checked_members.py:64`<br>`core/queue/merge_checked_base.py:11`<br>`core/queue/prove_set_units.py:11`<br>`core/queue/unit_folders.py:9`<br>`core/queue/unit_step_keys.py:13`<br>`core/validation/run_land_check.py:13`<br>`zone_zit_steps.py:15` |
| `268 from codeteam_unit_record_refusal import unit_record_refusal` | `270 from dan.testsel.records import unit_record_refusal` | `core/queue/checked_members.py:37` |
| `269 from codeteam_loose_owned_tests import loose_owned_tests` | `271 from codeteam_loose_owned_tests import loose_owned_tests` | `core/queue/unit_folders.py:9`<br>`zone_zit_steps.py:18` |
| `270 from codeteam_recheck_batch import recheck_batch` | `272 from dan.review.recheck import recheck_batch` | `core/recheck/recheck_ready.py:11` |
| `271 from codeteam_batch_row import batch_row` | `273 from dan.review.recheck import batch_row` | `core/recheck/recheck_one.py:19` |
| `272 from codeteam_batch_owner import batch_owner` | `274 from dan.review.attribution import batch_owner` | — |
| `273 from codeteam_itest_lock import itest_lock` | `275 from codeteam_itest_lock import itest_lock` | `core/recheck/recheck_one.py:20` |
| `274 from codeteam_open_test_findings import open_test_findings` | `276 from dan.review.findings import open_test_findings` | `core/recheck/apply_recheck_findings.py:24` |
| `275 from codeteam_generated_key import generated_key` | `277–278 dan.zone.workspace.generated_key bound with LocalFiles` | `core/queue/g1_outside_walls.py:13`<br>`generated_targets.py:13` |
| `276 from codeteam_generated_crossing import generated_crossing` | `279 from dan.paths.walls import generated_crossing` | `core/queue/crossing_files.py:6` |
| `277 from codeteam_add_recheck_commit import add_recheck_commit` | `280 from dan.review.recheck import add_recheck_commit` | `core/recheck/apply_recheck_findings.py:33` |
| `278 from codeteam_step_zone import step_zone` | `281 from dan.review.attribution import step_zone` | `core/recheck/recheck_one.py:32` |
| `279 from codeteam_recheck_owner import recheck_owner` | `282 from dan.review.attribution import recheck_owner` | `core/recheck/recheck_one.py:32` |
| `280 from codeteam_recheck_slow_report import recheck_slow_report` | `283 from codeteam_recheck_slow_report import recheck_slow_report` | `core/recheck/recheck_one.py:31` |
| `281 from codeteam_recheck_at import recheck_at` | `284 from codeteam_recheck_at import recheck_at` | `core/recheck/recheck_one.py:20` |
| `282 from codeteam_ready_batch import ready_batch` | `285 from dan.review.batches import ready_batch` | `core/recheck/advance_queue.py:36` |
| `283 from codeteam_entry_priority import entry_priority` | `286 from dan.review.batches import entry_priority` | `core/queue/queue_priorities.py:18` |
| `284 from codeteam_batch_tree import batch_tree` | `287 from dan.review.batches import batch_tree` | — |
| `285 from codeteam_integration_send_back import integration_send_back` | `288 from dan.failures.integration import integration_send_back, step_failed` | — |
| `286 from codeteam_queue_batch import queue_batch` | `289 from codeteam_queue_batch import queue_batch` | `core/recheck/advance_queue.py:46` |
| `287 from codeteam_land_one import land_one` | `292 from codeteam_land_one import land_one` | `core/recheck/cmd_land_one.py:12` |
| `288 from codeteam_moved_line import moved_line` | `293 from codeteam_moved_line import moved_line` | `core/queue/cmd_land_next.py:10` |
| `289 from codeteam_warm_itest import warm_itest` | `294 from codeteam_warm_itest import warm_itest` | `core/wo_trees/wo_cut_git.py:11` |
| `290 from codeteam_term_handlers import term_handlers` | `295 from codeteam_term_handlers import term_handlers` | `core/queue/cmd_land.py:30` |
| `291 from codeteam_keep_stage2_records import keep_stage2_records` | `296 from codeteam_keep_stage2_records import keep_stage2_records` | `core/review/record_landing_members.py:11` |
| `292 from codeteam_record_paths import record_paths` | `297 from dan.testsel.records import record_paths` | `core/landing/step_results.py:33` |
| `293 from codeteam_test_run_s import test_run_s` | `298 from dan.timefmt.intervals import test_run_s` | `core/queue/check_and_queue.py:15`<br>`core/queue/slow_tests_flag.py:8` |
| `294 from codeteam_serial_results import serial_results` | `299 from codeteam_serial_results import serial_results` | `core/landing/step_results.py:43` |
| `295 from codeteam_json_paths import json_paths as _paths` | `300 from dan.testsel.scope import json_paths as _paths` | `core/api_delta/api_delta.py:34` |
| `296 from codeteam_interface_blast import interface_blast` | `301 from codeteam_interface_blast import interface_blast` | `core/interface_changes/interface_changes.py:15` |
| `297 from codeteam_own_plus import own_plus` | `302 from dan.review.changes import own_plus` | `core/interface_changes/interface_changes.py:22` |
| `298 from codeteam_declared_seed import declared_seed` | `303 from dan.testsel.scope import declared_seed` | `core/interface_changes/interface_changes.py:35` |
| `299 from codeteam_seed_zones import seed_zones` | `304 from codeteam_seed_zones import seed_zones` | `core/interface_changes/interface_changes.py:37` |
| `302 from codeteam_file_test_rows import file_test_rows` | `307 from dan.failures.vitest_failures import file_test_rows` | `core/validation/team_validation_tests.py:16` |
| `303 from codeteam_validation_log import validation_log` | `308 from dan.review.findings import validation_log` | `bisect_probe.py:24,25`<br>`core/validation/validation_test_rows.py:17` |
| `304 from codeteam_doc_fix_reviewer import doc_fix_reviewer` | `309 from dan.review.documents import doc_fix_reviewer` | `core/review/cmd_doc_fix.py:13` |
| `305 from codeteam_doc_fix_refusal import doc_fix_refusal` | `310 from dan.review.documents import doc_fix_refusal` | `core/review/doc_fix_commit.py:19` |
| `306 from codeteam_source_mtimes import source_mtimes` | `311 from codeteam_source_mtimes import source_mtimes` | `clone_build_output.py:33`<br>`core/wo_trees/warm_clone.py:13` |
| `307 from codeteam_move_doc_fix_tip import move_doc_fix_tip` | `312 from dan.review.documents import move_doc_fix_tip` | `core/review/doc_fix_move_tip.py:5` |
| `308 from codeteam_doc_fix_message import doc_fix_message` | `313 from dan.review.documents import doc_fix_message` | `core/review/cmd_doc_fix.py:17` |
| `309 from codeteam_pid_alive import pid_alive` | `314–315 ProcAdapter().pid_alive` | `core/validation/stage_alive.py:2` |
| `310 from codeteam_find_tool import find_tool` | `316 from dan.program.tools import find_tool` | `ccjin_g7_steps.py:17`<br>`ccjin_proven.py:12`<br>`ccjin_unit_status.py:10`<br>`ccjin_units_proven.py:17`<br>`ccjin_zit.py:36`<br>`cctao_check_run.py:19`<br>`core/landing/zone_tests.py:19`<br>`core/queue/jin_receipts_passing.py:57`<br>`core/validation/ccjin_validate.py:28`<br>`cover_members.py:21`<br>`cover_paths.py:12`<br>`g1_stands.py:26`<br>`rebase_touch.py:17` |
| `311 from codeteam_test_moves import test_moves` | `317 from dan.paths.moves import test_moves` | `core/comment_only/diff_test_moves.py:18` |
| `312 from codeteam_owe_test_moves import owe_test_moves` | `318 from dan.paths.moves import owe_test_moves` | `core/queue/owe_member_moves.py:9` |
| `313 from codeteam_batch_name import BATCH as _BATCH, batch_name as _batch_name` | `319 from dan.review.attribution import BATCH as _BATCH, batch_name as _batch_name` | `core/recheck/apply_recheck_findings.py:20,25,46,60` |
| `314 from codeteam_refusal_cause import refusal_cause as _refusal_cause` | `320 from dan.review.attribution import refusal_cause as _refusal_cause` | `core/recheck/apply_recheck_findings.py:20,55`<br>`core/recheck/open_recheck_finding.py:22,24` |
| `315 from lane_branch_head import lane_branch_head` | `321 from lane_branch_head import lane_branch_head` | `core/queue/checked_members.py:12`<br>`core/recheck/advance_queue.py:34`<br>`core/review/cleanup_landing.py:5`<br>`core/review/land_entry.py:13` |
| `316 from lane_cleanup_landing import lane_cleanup_landing` | `322 from lane_cleanup_landing import lane_cleanup_landing` | `core/review/cleanup_landing.py:5` |
| `317 from lane_entry_moved import lane_entry_moved` | `323 from lane_entry_moved import lane_entry_moved` | `core/queue/checked_members.py:12` |
| `318 from lane_hold_moved import lane_hold_moved` | `324 from lane_hold_moved import lane_hold_moved` | `core/recheck/advance_queue.py:33`<br>`core/review/land_entry.py:13` |
| `319 from lane_hold_moved_owed import lane_hold_moved_owed` | `325 from lane_hold_moved_owed import lane_hold_moved_owed` | `core/recheck/advance_queue.py:33` |
| `320 from lane_entry_refused import lane_entry_refused` | `326 from lane_entry_refused import lane_entry_refused` | `core/review/land_entry.py:10` |
| `322 from lane_review_features import lane_review_features` | `328 from dan.review.findings import lane_review_features` | `core/review/cmd_finding.py:31` |
| `324 import codeteam_refresh_lanes` | `330 import codeteam_refresh_lanes` | `core/validation/refresh_team_lanes.py:7` |

### Other loading routes

Paths below are relative to `bin/land_v55/` unless otherwise indicated. Original lines for every literal module mention appear in the inventory. The fragment loader and dynamic dispatch make a search for import declarations alone incomplete.

| Route before | Route after |
| --- | --- |
| `core/shared/bind_v55.py:6–9` loads the v55 binder by spec, executes its module and merges bound names into land globals. | Same route. The v55 files continue to read host names at call time. |
| `core/landing/step_failed.py` supplied a second outcome rule through exec. | `bin/codeteam-land:288` binds the one rule from `dan.failures.integration`. |
| `core/landing/step_results.py:6` imports the timing module again for interface extraction. | Same line imports `dan.timefmt.build_seconds` under the local alias. |
| `core/runners/cmd_service.py` and its exec-loaded reinstall helper used launchd and runner_jobs. Plist, service and restart files imported the same labels. | `cmd_service.py:4–5` binds services and model jobs. `plist_path.py`, `service_jobs.py` and `core/validation/runner_restart.py` import model jobs at line 4. `request_runner_restarts.py` uses the entry’s file-bound runner_jobs. No second reinstall helper is executed. |
| `core/docs_pass/guard_walls.py:13`, `core/queue/outside_walls.py:30` and `clean_integration_folder.py:13` imported lane_walls. | The reader is bound in `dan.program.walls`. Refusal and lockfile rules are in `dan.paths.walls`. |
| `core/validation/remote_free_gib.py:11` read the disk helper by path and sent it over SSH stdin. | Reads `lib/dan/buildq/capacity.py` and appends a standalone stdlib process binding. The remote host needs no Dan installation. |
| `core/validation/stage_alive.py` received pid_alive through exec. | It retains the alias bound to the process adapter by the entry. |
| `core/validation/cmd_promote.py:11`, `refresh_team_lanes.py:6` and `core/review/remove_finished_v54_trees.py:4` used local imports. | The first two imports remain. The entry imports unlanded commits at line 291. The fragment uses the bound name at line 86. The carried-order check uses the same reader. |
| `share/codeteam_queue_batch.py:24` imported the old callee lookup. The old carried order imported its own commit reader. Warm clone and the blocking itest lock acquired independent file handles. | `bin/codeteam-land:290–291,332–345` binds the batch callee lookup, commit reader, branch head, lock and warm clone, unscoped reach, interface blast and seed query. The namespace passed by `core/recheck/advance_queue.py` exposes `batch_callees` to the queue. The v55 binder keeps its own frame-based `failing_test_callees`. |
| `core/validation/restart_targets.py`, `after_promote.py` and `move_live_checkout.py` follow import text, quoted filenames and share sibling patterns via `codeteam_program_modules`. | The scanner still covers share code. Runtime Python paths under `lib/dan` restart all three targets, with testing and layer helpers excluded. The old launchd, runner, hang, job, team-slot and finding names in restart classification describe promotion diffs. They do not load deleted code. |
| `bin/codeteam` loads `session/__init__.py` by path. Its FILES loop executes host-bound modules. Other tools use `session/_tool_load.py:20`. | The separate session hosts remain separate from land globals. The checkout’s lib path is available to the tools. |
| `session/api_resume/run_elsewhere.py:21` and `session/check_team/runner_checks.py:8` inserted share and read label prefixes. | Insert lib and read `dan.model.jobs` on the same lines. |
| `session/check_team/tool_versions.py:37` and `session/manifest/tool_version.py:16` imported find_tool. | `dan.program.tools` at lines 34 and 13, respectively. |
| `session/watch/cmd_watch.py:38` and `session/rt/alive.py:10` imported the PID reader. | The process adapter at lines 36 and 7. `bin/codeteam-rt` adds lib before loading session tools. |
| `session/doors/walls_refusals.py:16`, `session/doors/cmd_push_up.py:21` and `session/roles/render_roles.py:107` used lane_walls and walls_owns. | The program reader, pure walls and lane rules at lines 13–14, 21 and 107. |
| `session/say/cmd_say.py:7–9` and `v2/codeteam2/command_ports.py:33` loaded the mail module via a file spec. | Both use `dan.program.mail.mail_route`, backed by `dan.team.mail_route`. `v2/codeteam2/program.py:35–36` also replaced its installer file spec with the import at line 17. |
| `session/main/main.py:189` inserts share and calls `__import__("codeteam_sync_lanes")`. `session/api_resume/branch_leftovers.py:32–34`, `tm_exclude_team.py:10–11` and `session/launch/tmux_add.py:10–12` import after adding share. | Unchanged W7 routes. Time Machine now loads without sibling files. |
| The old host loader computed four families of share filenames. | `codeteam_hang.py:21` → `dan.timefmt.hang`, `codeteam_launchd.py:34,40` → model jobs and the launchd adapter, `codeteam_kinds_pytest.py:42` → `dan.program.kinds`, `codeteam_tm.py:54` → the retained parent. |
| Pytest plugin strings in `jin.toml:278,381`, zone’s child command and the plugin’s own collection probe used the share name. | All use `-p dan.program.kinds` and the checkout lib directory on PYTHONPATH. No repository plist directly names a retired W6b module. Hook settings still point at the original ten entry paths where configured. |

## Cases requiring the external environment

Each row below failed or errored on the baseline and the migrated tree. Node IDs are taken from the pytest summaries. The grouped counts above do not include any of these as passes.

### Runtime

- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_compact_now[differs]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_compact_now[match]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_tick[compact-differs]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_tick[compact-match]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_tick[compact-missing]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_tick[exit-differs]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_tick[exit-match]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_tick[exit-missing]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_resume_api_stalled[differs]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_resume_api_stalled[match]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_resume_api_stalled[missing]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out[direct-differs]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out[direct-match]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out[direct-missing]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out[direct-probe]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out[direct-terminal]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out[direct-unicode-name]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out[direct-unrelated]`
- `ERROR tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out[parent-descendant]`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_cmd_procreg`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_owner_matches[differs-False]`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_owner_matches[match-True]`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_precise_kill[differs-False]`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_precise_kill[match-True]`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_proc_start[gone]`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_proc_start[live]`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_register`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_settle_launching[child]`
- `FAILED tests/runtime/integration/test_v55_owner_gate.py::test_v55_swap_out_no_server`

### Zone

- `ERROR zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_put_folder_on[other-revision]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_put_folder_on[own-zone]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_remove_folder[unknown]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_sparse_list[expected0]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_widen_folder[detached]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_widen_folder[other-branch]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_widen_folder[zone]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_would_merge[clean]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_would_merge[conflict]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_would_merge[partner-clean]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_would_merge[partner-conflict]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_join[conflicted]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_join[joined]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_join[moved]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_land[change-id]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_land[change-prefix]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_land[commit]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_land[conflicted]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_move_zones[conflicted]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_move_zones[current-at-origin]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_move_zones[current-stale]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_move_zones[published]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_move_zones[resquash-unchanged]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_publish`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_reset_integration`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_squash[json-flag]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_squash[ordinary]`
- `ERROR zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_withdraw`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_add_request_folder[landing-set]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_add_zone_folder[zone]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_join[partner-conflict]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_join[partner-moved]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_contract_join[partner-unchanged]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_folder_verbs[need]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_folder_verbs[remove]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_folder_verbs[request]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_folders_real.py::test_ccwuji_request_collapses_need`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_rework[absent]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_rework[dash-message]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_rework[more-work]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_rework[relabel]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_squash_out[absent]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_landing_real.py::test_ccwuji_reader_contract_squash_out[squashed]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_move_zones_busy_real.py::test_move_zones_busy_real`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_move_zones_carried_real.py::test_move_zones_carried_only[carried]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_move_zones_carried_real.py::test_move_zones_carried_only[joined-again]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_move_zones_docs_real.py::test_move_zones_docs_publish[ccwuji-0.9.5]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_move_zones_vanished_real.py::test_move_zones_vanished_real`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_receipts_real.py::test_receipt_conflicts[other-file]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_receipts_real.py::test_receipt_conflicts[rework]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_receipts_real.py::test_receipt_conflicts[squash]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_receipts_real.py::test_rework_receipt_settle_after_publish[dirty-zone-folder]`
- `FAILED zone/tests/integration/test_codeteam_ccwuji_receipts_real.py::test_rework_receipt_settle_after_publish[origin-only-dir]`
- `FAILED zone/tests/integration/test_codeteam_disk_free_real.py::test_disk_free_gib_on_worktree`
- `FAILED zone/tests/integration/test_codeteam_jj_publish_origin_moved_real.py::test_publish_refuses_when_origin_moved`
