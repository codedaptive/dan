# W7b · Team sessions and companion tools

Worktree `dan-w7b` at `86fcd2d04`. The scope is the 241 Python files from `launch` through `worktrees` in `bin/land_v55/session`, plus the two W6b share helpers. The table below accounts for all 243 sources. The two land loaders and the session binder belong to W7a. No commit or push was made.

## Merge instructions

1. Construct `dan.runtime.session.Session` once per load using `dan.program.session.runtime_ports()`. The Session class statically composes the jobs in the table. Supply W7a's callbacks and entry constants in the next table, and set `usage` to the program docstring. Keep the per-load `Team` subclass for v2's LoopManifest. Set `AUTO_MODE_ENVIRONMENT` from `session.launch_environment()` after the program chooses TOOL_DIR.
2. Bind the 212 names in `tests/program/test_runtime_bindings.py` under `EXPORTS["codeteam"]` from that session. Bind methods as methods, keep static functions and constants intact and preserve rebinding of mutable command state. The six program checks also cover 58 names across the five standalone tools. They load each program in an isolated child and check the actual entry namespace. No original smoke case or golden was changed.
3. Until W7a replaces FILES, its loader opens all 193 of these session paths unconditionally. They contain assignments or imports only. The temporary program helper `dan.program.session_binding.session_for` connects the legacy namespace to one Session per load. Remove those paths and that helper together when switching the binder. The loop loader is also the direct path used by `tests/program/test_loop_modules.py`. Move that probe to `dan.program.session.loop_module` at the same time. Two additional declarations remain for check-team's direct loads of package_checks and record_ignore_checks. Replace those loads with `Packages(runtime_ports()).package_checks` and `Packages.record_ignore_checks` before removing the two declarations. The other 48 sources were deleted. No old path retains a function body.
4. The standalone commands use `Supervisor` (rt), `WatchAgent`, `Own`, `Question` and `TypeAll`. Supervisor also supplies the session's cached process tools. The program supplies SSH to Own and HOME, Team and identity_refused to TypeAll. WatchAgent and Session use the same Seats and Transcript implementations. The names HOUR and IDLE_CHECK from the rt entry live on Supervisor. The process-specific limits COMPACT_AFTER, EXIT_AFTER, EXIT_WAIT and KILL_WAIT are set by Supervisor at construction. PROJECTS lives on WatchAgent. Native spawning for own/main is in `lib/dan/adapters/session.py`.
5. W8 supplies `land.Team`, `land.append_findings` and `land.g1_outside_walls` through W7a's `land_module()` in Planning.plan_check and Planning.plan_walls. The published log reader calls the program's `_published_file` to read W8's `land_v55.land_files.PUBLISHED_FILE`. Update its import when W8 moves the constant. Keep the reader and receipt-path decisions unchanged through the J6 join.

## What changed

- Session jobs take their effects from `dan.ports.session.RuntimePorts`. The program supplies the arguments at call time, the interpreter path, clock, files, process table, command runner, streams, environment and filesystem operations. The loop dependencies are program imports. The session package contains no loader, host access or adapter import.
- `dan.fakes.session.FakeCommand` runs programs on FakeProc. `lib/dan/contracts/session.py` exercises capture, text conversion, checked errors, missing executables and uncaptured results on both implementations using the existing process fixture. The tests of registry rollback and launch pacing use FakeFiles and FakeClock. The adapter-level permission test remains a separate program test.
- Manifest loading and the default session root use `dan.manifest.reader` in Team and Seats. This removes two TOML allowlist lines. The two preflight paths now use one index query implementation. Shared launch constants, role text, the supervisor’s cron PATH and process helpers have one definition each. The role and preflight tests no longer extract code with exec. The two separate recording jobs keep distinct methods so pane diagnostics cannot replace plan recording.
- The runtime lane retains its sources. The shared lane retains lane_sync.py and terminal_start.py as well as the ports, adapter, fakes and contracts. The Jin process check includes the new contract. Program and runtime test roots include their new files, and the runtime dependencies replace the obsolete share paths.

## Ting candidates

The December 13 export contains no candidate whose source is one of the 243 assigned files. The following related test duplicates were removed in this worktree. Numbers are zero-based positions in the export.

| Candidate | Disposition |
| --- | --- |
| 0 | The own and question standalone checks share `dan.testing.session_checks.Checks`. Other workers' standalone scripts are outside this change. |
| 43 | The patrol binding case reuses the runtime fixture. The tmux integration cases use Terminal, the real terminal startup helper and a fake clock. Only one program-loading fixture remains among the three. |
| 73 | The two Kong render suites share the kong_role_team fixture built from role_team. |

## Verification

The before column comes from the merged W6 report. After counts combine disjoint portions and replace a failed status only when that same case passed a focused rerun. Columns are passed / skipped / failed / errors. Runs used Homebrew Python 3.15 with an empty CODETEAM_MANIFEST from this worktree. The layer tests overlap unit.

| Suite | W6 merged | W7b |
| --- | --- | --- |
| tests/program | 144 / 0 / 0 / 0 | 152 / 0 / 0 / 0 |
| tests/runtime | 2820 / 26 / 10 / 19 | 2823 / 26 / 10 / 19 |
| zone/tests including integration | 1322 / 340 / 1 / 0 | 1322 / 340 / 1 / 0 |
| v2/tests | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 |
| tests/unit | 1341 / 0 / 0 / 0 | 1342 / 0 / 0 / 0 |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 |
| tests/buildq_program | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 |
| lib/dan/contracts/*.py | 329 / 13 / 0 / 0 | 337 / 13 / 0 / 0 |
| layers | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 |

- The program run had 151 passes and a 30-second child timeout in test_review_record_loads_zone_tool. The unchanged test passed on retry. All six new export cases and both permission cases passed.
- The runtime directory reached the time limit at 908 cases. The next 1,266 passed before a temporary progress logger tried to read argv during a test that replaces it. The final 704 cases ran after the logger was fixed. The two preflight CLI index cases originally exposed an overwritten callback and passed after preserving caller-supplied values. The 18 type-all failures exposed import-time capture of HOME and Team. The complete 22-case exit-dialog file passed with call-time lookup restored. Nine converted test files passed 63 cases against the fake session. The integration-only Terminal group passed all five cases. The standalone own and question scripts both reported all checks passed. After converting transcript and wait-limit tests to shared fakes and removing the watch-agent globals link, 88 focused cases passed, including the real sidecar lock tests. All six unchanged watch-agent and codeteam-rt golden cases passed separately.
- The index, HOME and seat-file tests now use Planning and the launch environment builder directly. All 27 passed. The three tool-lookup integration cases use Lanes directly and passed with the program timeout retry. The argument, mail, bundle and binding selection passed 31 cases and all 14 unchanged codeteam goldens passed. After removing stale entry imports, the final 14 companion entry and export checks passed. These focused cases overlap the suite counts.
- A source audit compared the 243 input paths with the table and checked that every destination exists and no old definitions remain. All runtime conditions name existing test functions. The scoped Ruff checks for unresolved names, redefinitions and unused locals passed, as did `git diff --check`.
- Runtime’s 10 failures and 19 setup errors match the 29 W6 owner-gate node IDs and statuses exactly. Process discovery and tmux sockets are restricted here. Zone stopped at 1,621 cases and resumed for the remaining 42. The only failure was the previously reported test_codeteam_disk_free_real.py::test_disk_free_gib_on_worktree. The integration group was not forced globally.
- Unit passed 1,341 cases and 17 subtests. A new environment scanner regression added after that run passed alongside the other 24 environment checks and all 67 layer cases. The two allowlist lines removed were the Team and seat_of TOML migration reminders.
- The prospective ownership check included new files and excluded deletions. It reported 4,588 paths, zero overlaps, and 164 unowned paths outside lib and v2. The assigned runtime and shared paths have owners. Both TOML files parse. I initially ran the interface checker with default external roots. I interrupted it during its search of `~/devlop/team-*` for hook settings. It may have read metadata or hook settings in the two excluded live folders. I made no writes there. I used empty teams and launchd roots for the checkout-only check.
- Interface extraction follows the codeteam parser, ports.env reads, loop module calls and W7a's land_module definition across the move. The scanner's package_helpers.py bridge can go with W7a's old loader. The land and shared interface inventories use the new module names for PUBLISHED_FILE, sync_lanes_command and tmux_terminal_start. The checkout-only scan reported eight lanes, zero missing items and zero missing documents.
- V2 reached 353 passes, 139 skips and 468 passing subtests at the time limit. The remaining 1,649 cases completed with 1,547 passes, 102 skips and 1,559 passing subtests. Together they match W6, including all 2,027 subtests.
- Contracts collected 350 cases. The first 19 passed before the real Jin batching fixture reached the time limit. A narrower run reached the same limit in that case with no additional results. Of the remaining 330 cases, 317 passed and 13 skipped. All eight session cases passed against the adapter and fake. The isolated `lib/dan/contracts/ccjin.py::test_batches[ccjin]` passed in 267.48 seconds with `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1`. No test or fixture was changed for this retry.

## Names supplied by other code

The following are reads in the relocated jobs. Entries are grouped by the original bound name and the method using it. The program supplies constants and W7a supplies the session operations. Session already imports the manifest helpers land_v55, landing and landing_branch, and SESSION_ENV_DEFAULTS comes from dan.manifest.launch. TOOL and TOOL_DIR are initialized from the checkout.

| Name | Readers under `dan.runtime` |
| --- | --- |
| `CLAUDE_BIN` | `scripts.write_launch_script` |
| `CLAUDE_ENTRIES` | `bundle.seed_claude_home`, `provision.foreign_claude`, `provision.provision_claude`, `scripts.seat_files` |
| `CRON_JOBS` | `commands.main` |
| `MCP_FILE` | `scripts.seat_files`, `scripts.write_launch_script` |
| `MESSAGE_TYPES` | `role_values.common_values`, `say.cmd_say` |
| `ROLES_DIR` | `roles._lane_template`, `roles.render_roles` |
| `SESSION_ENV_DEFAULTS` | `scripts.session_env` |
| `TERMINAL_APP` | `launch.cmd_launch`, `terminal.open_terminal`, `terminal.tmux_add`, `typing_panes.type_into` |
| `TMUX` | `launch.cmd_launch`, `terminal.tmux`, `terminal.tmux_add` |
| `TMUX_SOCKET` | `launch.cmd_launch`, `terminal.tmux`, `terminal.tmux_add` |
| `TMUX_START_WAIT_S` | `terminal.tmux_add` |
| `TOOL` | `scripts.write_restart_file`, `session.__init__`, `team.cmd` |
| `TOOL_DIR` | `bundle.bundle_settings`, `bundle.seed_claude_home`, `commands.main`, `role_values._is_tool_dir`, `role_values.common_values`, `role_values.process_owner`, `roles.land_cmd`, `say._codeteam2`, `say._peer_manifest`, `say.cmd_say`, `scripts.launch_exports`, `scripts.launch_settings`, `scripts.session_path_head`, `session.__init__`, `session.launch_environment` |
| `WINDOWS_FILE` | `terminal.window_for`, `terminal.windows_mode` |
| `_git_env` | `idle.put_to_sleep`, `sleep.cmd_sleep` |
| `_last_activity` | `ledger._landing_holds` |
| `approval_mode` | `approvals.approval_role_values`, `roles.render_roles` |
| `branch_exists` | `lanes.resolve_base`, `worktrees.ensure_branch`, `worktrees.ensure_worktree` |
| `branch_leftovers` | `patrol.cmd_patrol` |
| `check_feature` | `sleep.cmd_await` |
| `clean_git_locks` | `worktrees.ensure_worktree` |
| `cmd_accept` | `commands.main` |
| `cmd_approve` | `commands.main` |
| `cmd_backup` | `commands.main` |
| `cmd_branch_audit` | `commands.main` |
| `cmd_compact_now` | `commands.main` |
| `cmd_discard` | `commands.main` |
| `cmd_init` | `commands.main` |
| `cmd_integrate` | `commands.main` |
| `cmd_link_guides` | `commands.main` |
| `cmd_promote` | `commands.main` |
| `cmd_pull_down` | `commands.main` |
| `cmd_push_up` | `commands.main` |
| `cmd_ready` | `commands.main` |
| `cmd_register` | `commands.main` |
| `cmd_remove_worktree` | `commands.main` |
| `cmd_retire` | `commands.main` |
| `cmd_squash` | `commands.main` |
| `cmd_sweep` | `commands.main` |
| `cmd_sweep_accepted` | `commands.main` |
| `cmd_sweep_branches` | `commands.main` |
| `cmd_unit` | `commands.main` |
| `cmd_wake` | `commands.main` |
| `codegraph_run` | `planning.preflight_lookup_cli` |
| `common_dir` | `worktrees.ensure_worktree` |
| `cron_lock` | `idle.cmd_tick` |
| `cut_base` | `planning._git_diff` |
| `designer_landing` | `roles.render_roles` |
| `flat` | `team.design_wt_expected` |
| `git` | `backups.remote_backup_warning`, `lanes.discover_lanes`, `pins.cmd_repin`, `planning._git`, `rt_sweep.cmd_sweep`, `snapshots.cmd_drop`, `status.ahead`, `status.cmd_status`, `teardown.cmd_teardown`, `worktrees.backup`, `worktrees.ensure_branch`, `worktrees.ensure_worktree`, `worktrees.guard_push` |
| `git_error_line` | `backups.sweep_backups` |
| `head_branch` | `pins.cmd_repin`, `status.detached_worktrees`, `worktrees.ensure_worktree` |
| `history_problem` | `planning.plan_check` |
| `is_dirty` | `pins.cmd_repin` |
| `land_module` | `planning.plan_check`, `planning.plan_walls` |
| `land_template` | `roles._lane_template`, `roles.render_roles` |
| `land_v55` | `backups.local_leftovers`, `backups.remote_backup_warning`, `backups.sweep_backups`, `lanes.lane_cwd`, `lanes.zone_fallback`, `patrol.patrol_preamble`, `planning.plan_check`, `promotion.landing_promotion`, `provision.relink_claude`, `role_values.branch_rows`, `roles._lane_template`, `roles.render_roles`, `scripts.launch_exports`, `scripts.session_env`, `status.status_summary`, `worktrees.backup`, `worktrees.v55_provision` |
| `landing` | `lanes._zone_folder_lane`, `patrol.cmd_patrol`, `promotion.promotion_text`, `role_values.branch_rows`, `role_values.common_values`, `roles._lane_template`, `roles.folders_section`, `roles.lab_lands`, `roles.render_roles`, `worktrees.refuse_landing_checkout` |
| `landing_branch` | `promotion.landing_promotion`, `role_values.branch_rows`, `role_values.common_values`, `worktrees.refuse_landing_checkout` |
| `landing_note` | `role_values.common_values` |
| `landing_promotion_v55` | `promotion.landing_promotion` |
| `out` | `pins.cmd_repin`, `status.cmd_status` |
| `ref_exists` | `lanes.discover_lanes`, `lanes.resolve_base`, `pins.cmd_repin`, `snapshots.cmd_snapshot` |
| `repo_name_of` | `lanes.lane_wt`, `team.pin_path`, `team.repo_name` |
| `review_mode` | `approvals._review_values`, `roles.render_roles` |
| `run_elsewhere` | `commands.main` |
| `short` | `lanes.lane_wt`, `snapshots.cmd_snapshot`, `team.pin_path`, `team.tier_wt` |
| `sweep_builds_and_units` | `commands.main` |

## Source and binding inventory

Old paths are relative to `bin/land_v55/session/` except for the two `share/` rows. New paths are relative to `lib/dan/runtime/` except where prefixed by `lib/`. The program column abbreviates `codeteam-rt`, `codeteam-own`, `codeteam-type-all`, `codeteam-question` and `codeteam-check-team` by suffix. Direct means a static import. Internal means an index helper that no program binds.

| Old path | New path | Names | Program |
| --- | --- | --- | --- |
| `launch/_constants.py` | `session.py` | `TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS`, `_terminal_launch_lock`, `_last_terminal_launch`, `AUTO_MODE_ENVIRONMENT` | codeteam |
| `launch/cmd_launch.py` | `launch.py` | `cmd_launch` | codeteam |
| `launch/launch_exports.py` | `scripts.py` | `launch_exports` | codeteam |
| `launch/launch_flags.py` | `scripts.py` | `launch_flags` | codeteam |
| `launch/launch_settings.py` | `scripts.py` | `launch_settings` | codeteam |
| `launch/launch_target.py` | `launch.py` | `launch_target` | codeteam |
| `launch/open_terminal.py` | `terminal.py` | `open_terminal` | codeteam |
| `launch/osa.py` | `terminal.py` | `osa` | codeteam |
| `launch/reserve_terminal_launch_slot.py` | `terminal.py` | `reserve_terminal_launch_slot` | codeteam |
| `launch/resume_here.py` | `launch.py` | `resume_here` | codeteam |
| `launch/say_zone_fallback.py` | `launch.py` | `say_zone_fallback` | codeteam |
| `launch/session_live.py` | `launch.py` | `session_live` | codeteam |
| `launch/tmux.py` | `terminal.py` | `tmux` | codeteam |
| `launch/tmux_add.py` | `terminal.py` | `tmux_add` | codeteam |
| `launch/tmux_attached.py` | `terminal.py` | `tmux_attached` | codeteam |
| `launch/tmux_setup.py` | `terminal.py` | `tmux_setup` | codeteam |
| `launch/transcript_exists.py` | `launch.py` | `transcript_exists` | codeteam |
| `launch/transcript_here.py` | `launch.py` | `transcript_here` | codeteam |
| `launch/window_for.py` | `terminal.py` | `window_for` | codeteam |
| `launch/windows_mode.py` | `terminal.py` | `windows_mode` | codeteam |
| `launch/write_launch_script.py` | `scripts.py` | `write_launch_script` | codeteam |
| `launch/write_restart_file.py` | `scripts.py` | `write_restart_file` | codeteam |
| `local_leftovers.py` | `backups.py` | `local_leftovers` | codeteam |
| `main/main.py` | `commands.py` | `main` | codeteam |
| `manifest/Team.py` | `team.py` | `Team` | codeteam |
| `manifest/_TeamPaths.py` | `team.py` | `_TeamPaths` | codeteam |
| `manifest/_TeamSessions.py` | `team.py` | `_TeamSessions` | codeteam |
| `manifest/_TeamTiers.py` | `team.py` | `_TeamTiers` | codeteam |
| `manifest/_constants.py` | `session.py` | `_TEAM_LOCK` | codeteam |
| `manifest/_zone_folder_lane.py` | `lanes.py` | `_zone_folder_lane` | codeteam |
| `manifest/discover_lanes.py` | `lanes.py` | `discover_lanes` | codeteam |
| `manifest/lane_branch.py` | `lanes.py` | `lane_branch` | codeteam |
| `manifest/lane_cwd.py` | `lanes.py` | `lane_cwd` | codeteam |
| `manifest/lane_ledger_dir.py` | `lanes.py` | `lane_ledger_dir` | codeteam |
| `manifest/lane_repo.py` | `lanes.py` | `lane_repo` | codeteam |
| `manifest/lane_wt.py` | `lanes.py` | `lane_wt` | codeteam |
| `manifest/load_json.py` | `records.py` | `load_json` | codeteam |
| `manifest/load_team.py` | `records.py` | `load_team` | codeteam |
| `manifest/release_team_lock.py` | `records.py` | `release_team_lock` | codeteam |
| `manifest/resolve_base.py` | `lanes.py` | `resolve_base` | codeteam |
| `manifest/save_json.py` | `records.py` | `save_json` | codeteam |
| `manifest/tool_version.py` | `lanes.py` | `tool_version` | codeteam |
| `manifest/zone_fallback.py` | `lanes.py` | `zone_fallback` | codeteam |
| `output/say_line.py` | `output.py` | `say_line` | codeteam |
| `output/warn.py` | `output.py` | `warn` | codeteam |
| `own/command.py` | `own.py` | `command` | own |
| `own/exit_status.py` | `own.py` | `exit_status` | own |
| `own/main.py` | `own.py`, `lib/dan/adapters/session.py` | `main` | own |
| `own/refused.py` | `own.py` | `refused` | own |
| `package_checks.py` | `packages.py` | `package_checks` | check-team |
| `patrol_preamble.py` | `patrol.py` | `patrol_preamble` | codeteam |
| `pins/cmd_repin.py` | `pins.py` | `cmd_repin` | codeteam |
| `plan_check.py` | `planning.py` | `plan_check` | codeteam |
| `plan_findings.py` | `planning.py` | `plan_findings` | codeteam |
| `plan_record_path.py` | `planning.py` | `plan_record_path` | codeteam |
| `plan_walls.py` | `planning.py` | `plan_walls` | codeteam |
| `preflight_lookup/_OutsideGit.py` | `preflight.py` | `_OutsideGit` | internal |
| `preflight_lookup/_Unusable.py` | `preflight.py` | `_Unusable` | internal |
| `preflight_lookup/_check_checkpoint.py` | `preflight.py` | `_check_checkpoint` | internal |
| `preflight_lookup/_check_git.py` | `preflight.py` | `_check_git` | internal |
| `preflight_lookup/_check_status.py` | `preflight.py` | `_check_status` | internal |
| `preflight_lookup/_file_block.py` | `preflight.py` | `_file_block` | internal |
| `preflight_lookup/_file_blocks.py` | `preflight.py` | `_file_blocks` | internal |
| `preflight_lookup/_json.py` | `preflight.py` | `_json` | internal |
| `preflight_lookup/_output.py` | `preflight.py` | `_output` | internal |
| `preflight_lookup/_tests_block.py` | `preflight.py` | `_tests_block` | internal |
| `preflight_lookup.py` | `preflight.py`, `session.py` | `preflight_lookup` | codeteam |
| `preflight_lookup_cli.py` | `planning.py` | `preflight_lookup_cli` | codeteam |
| `published_times.py` | `published.py` | `published_times` | codeteam |
| `published_wos.py` | `published.py` | `published_wos` | codeteam |
| `question/ask_line.py` | `question.py` | `ask_line` | question |
| `question/die.py` | `question.py` | `die` | question |
| `question/one_line.py` | `question.py` | `LIMITS`, `one_line` | question |
| `read_published_rows.py` | `published.py` | `read_published_rows` | codeteam |
| `receipt_path.py` | `planning.py` | `receipt_path` | codeteam |
| `record_ignore_checks.py` | `packages.py` | `record_ignore_checks` | check-team |
| `record_plan.py` | `planning.py` | `record_plan` | codeteam |
| `refuse_landing_checkout.py` | `worktrees.py` | `refuse_landing_checkout` | codeteam |
| `refuse_unowned_packages.py` | `packages.py` | `refuse_unowned_packages` | codeteam |
| `remote_backup_warning.py` | `backups.py` | `remote_backup_warning` | codeteam |
| `roles/_constants.py` | `role_text.py` | `PROCESS_RULE`, `PROCESS_RULE_NO_OWNER`, `PROCESS_RULE_CODETEAM`, `LAND_ORC_BULLETS`, `LAND_ORC_BULLETS_V55`, `LAND_ORC_APPROVAL_V55`, `LAND_ORC_FINDINGS_V55`, `LAB_LAND_ORC_BULLETS`, `CCJIN` | codeteam |
| `roles/approval_role_values.py` | `approvals.py` | `approval_role_values` | codeteam |
| `roles/base_recipients.py` | `roles.py` | `base_recipients` | codeteam |
| `roles/branch_rows.py` | `role_values.py` | `branch_rows` | codeteam |
| `roles/ccjin_values.py` | `approvals.py` | `ccjin_values` | codeteam |
| `roles/common_values.py` | `role_values.py` | `common_values` | codeteam |
| `roles/coord_name.py` | `roles.py` | `coord_name` | codeteam |
| `roles/deciders.py` | `roles.py` | `deciders` | codeteam |
| `roles/docs_model.py` | `roles.py` | `docs_model` | codeteam |
| `roles/folders_section.py` | `roles.py` | `folders_section` | codeteam |
| `roles/history_words.py` | `role_values.py` | `history_words` | codeteam |
| `roles/lab_lands.py` | `roles.py` | `lab_lands` | codeteam |
| `roles/land_cmd.py` | `roles.py` | `land_cmd` | codeteam |
| `roles/land_orc_bullets.py` | `promotion.py` | `land_orc_bullets` | codeteam |
| `roles/land_role_values.py` | `approvals.py` | `land_role_values` | codeteam |
| `roles/landing_promotion.py` | `promotion.py` | `landing_promotion` | codeteam |
| `roles/process_owner.py` | `role_values.py` | `process_owner` | codeteam |
| `roles/promotion_text.py` | `promotion.py` | `promotion_text` | codeteam |
| `roles/ready_recipients.py` | `roles.py` | `ready_recipients` | codeteam |
| `roles/render.py` | `roles.py` | `render` | codeteam |
| `roles/render_roles.py` | `roles.py` | `render_roles` | codeteam |
| `roles/retire_todo_step.py` | `roles.py` | `retire_todo_step` | codeteam |
| `roles/runs_ccjin.py` | `approvals.py` | `runs_ccjin` | codeteam |
| `roles/sync_lanes.py` | `lanes.py` | `sync_lanes` | codeteam |
| `roles/tier_recipient.py` | `roles.py` | `tier_recipient` | codeteam |
| `rt/alive.py` | `processes.py` | `alive` | rt |
| `rt/cmd_register.py` | `rt_registry.py` | `cmd_register` | rt |
| `rt/cmd_send.py` | `rt_mail.py` | `cmd_send` | rt |
| `rt/cmd_status.py` | `rt_registry.py` | `cmd_status` | rt |
| `rt/cmd_sweep.py` | `rt_sweep.py` | `cmd_sweep` | rt |
| `rt/cmd_tick.py` | `rt_registry.py`, `supervisor.py` | `COMPACT_AFTER`, `EXIT_AFTER`, `EXIT_WAIT`, `cmd_tick` | rt |
| `rt/cmd_watch.py` | `rt_mail.py` | `cmd_watch` | rt |
| `rt/compact_count.py` | `rt_registry.py` | `COMPACT_MARKERS`, `compact_count` | rt |
| `rt/git.py` | `rt_sweep.py` | `git` | rt |
| `rt/last_activity.py` | `rt_mail.py` | `last_activity` | rt |
| `rt/log.py` | `rt_registry.py` | `log` | rt |
| `rt/mail_dirs.py` | `rt_mail.py` | `mail_dirs` | rt |
| `rt/make_target.py` | `rt_registry.py` | `make_target` | rt |
| `rt/now.py` | `rt_registry.py` | `now` | rt |
| `rt/owner_matches.py` | `processes.py` | `owner_matches` | rt |
| `rt/precise_kill.py` | `processes.py`, `supervisor.py` | `KILL_WAIT`, `precise_kill` | rt |
| `rt/proc_command.py` | `processes.py` | `proc_command` | rt |
| `rt/proc_cwd.py` | `processes.py` | `proc_cwd` | rt |
| `rt/proc_start.py` | `processes.py` | `proc_start` | rt |
| `rt/put_to_sleep.py` | `rt_registry.py` | `put_to_sleep` | rt |
| `rt/registry.py` | `rt_registry.py` | `registry` | rt |
| `rt/registry_path.py` | `rt_registry.py` | `registry_path` | rt |
| `rt/stamp.py` | `rt_registry.py` | `stamp` | rt |
| `rt/unanswered.py` | `rt_mail.py` | `unanswered` | rt |
| `rt/wait_gone.py` | `processes.py` | `wait_gone` | rt |
| `runtime/_constants.py` | `session.py` | `_RT`, `IDLE_SENDER`, `COMPACT_AFTER_H`, `EXIT_AFTER_H`, `LAUNCH_GRACE_MIN`, `PATROL_IDLE_MIN`, `PATROL_DEAD_MIN`, `WAIT_STAGE`, `SWAP_IDLE_MIN` | codeteam |
| `runtime/_landing_holds.py` | `ledger.py` | `_landing_holds` | codeteam |
| `runtime/_lead_paths.py` | `ledger.py` | `_lead_paths` | codeteam |
| `runtime/_order_age_min.py` | `ledger.py` | `_order_age_min` | codeteam |
| `runtime/_row_waits.py` | `ledger.py` | `_row_waits` | codeteam |
| `runtime/_rt.py` | `registry.py` | `_rt` | codeteam |
| `runtime/cmd_patrol.py` | `patrol.py` | `cmd_patrol` | codeteam |
| `runtime/cmd_procreg.py` | `registry.py` | `cmd_procreg` | codeteam |
| `runtime/cmd_tick.py` | `idle.py` | `cmd_tick` | codeteam |
| `runtime/done_quiet_min.py` | `patrol.py` | `done_quiet_min` | codeteam |
| `runtime/idle_reply.py` | `idle.py` | `idle_reply` | codeteam |
| `runtime/lane_states.py` | `ledger.py` | `lane_states` | codeteam |
| `runtime/lane_work.py` | `ledger.py` | `lane_work` | codeteam |
| `runtime/last_activity.py` | `idle.py` | `last_activity` | codeteam |
| `runtime/launched_claude.py` | `registry.py` | `launched_claude` | codeteam |
| `runtime/lead_states.py` | `ledger.py` | `lead_states` | codeteam |
| `runtime/oldest_waiting.py` | `patrol.py` | `oldest_waiting` | codeteam |
| `runtime/owned_pane.py` | `typing_panes.py` | `owned_pane` | codeteam |
| `runtime/put_to_sleep.py` | `idle.py` | `put_to_sleep` | codeteam |
| `runtime/registry_file.py` | `registry.py` | `registry_file` | codeteam |
| `runtime/registry_txn.py` | `registry.py` | `registry_txn` | codeteam |
| `runtime/session_channel.py` | `idle.py` | `session_channel` | codeteam |
| `runtime/settle_launching.py` | `registry.py` | `settle_launching` | codeteam |
| `runtime/swap_out.py` | `patrol.py` | `swap_out` | codeteam |
| `runtime/transcript_of.py` | `registry.py` | `transcript_of` | codeteam |
| `runtime/transcript_quiet_min.py` | `patrol.py` | `transcript_quiet_min` | codeteam |
| `runtime/type_checked.py` | `typing_panes.py` | `type_checked` | codeteam |
| `runtime/type_into.py` | `typing_panes.py` | `type_into` | codeteam |
| `runtime/typed_off.py` | `typing_panes.py` | `typed_off` | codeteam |
| `say/chan_key.py` | `say.py` | `chan_key` | codeteam |
| `say/cmd_say.py` | `say.py` | `cmd_say` | codeteam |
| `say/deliver.py` | `say.py` | `deliver` | codeteam |
| `say/drop.py` | `say.py` | `drop` | codeteam |
| `say/forward_link.py` | `say.py` | `forward_link` | codeteam |
| `say/peer_inbox.py` | `say.py` | `peer_inbox` | codeteam |
| `say/post.py` | `say.py` | `post` | codeteam |
| `say/session_of.py` | `say.py` | `session_of` | codeteam |
| `seat_files.py` | `scripts.py` | `seat_files` | codeteam |
| `session_env.py` | `scripts.py` | `session_env` | codeteam |
| `session_path_head.py` | `scripts.py` | `session_path_head` | codeteam |
| `sleep/await_file.py` | `sleep.py` | `await_file` | codeteam |
| `sleep/awaited.py` | `sleep.py` | `awaited` | codeteam |
| `sleep/cmd_await.py` | `sleep.py` | `cmd_await` | codeteam |
| `sleep/cmd_nudge.py` | `sleep.py` | `cmd_nudge` | codeteam |
| `sleep/cmd_sleep.py` | `sleep.py` | `cmd_sleep` | codeteam |
| `sleep/live_tabs.py` | `sleep.py` | `live_tabs` | codeteam |
| `sleep/tab_of.py` | `sleep.py` | `tab_of` | codeteam |
| `sleep/tell_waiting_lanes.py` | `sleep.py` | `tell_waiting_lanes` | codeteam |
| `sleep/waiting_files.py` | `sleep.py` | `waiting_files` | codeteam |
| `sleep/waiting_for.py` | `sleep.py` | `waiting_for` | codeteam |
| `snapshots/cmd_drop.py` | `snapshots.py` | `cmd_drop` | codeteam |
| `snapshots/cmd_snapshot.py` | `snapshots.py` | `cmd_snapshot` | codeteam |
| `status/cmd_status.py` | `status.py` | `cmd_status` | codeteam |
| `status/detached_worktrees.py` | `status.py` | `detached_worktrees` | codeteam |
| `status_summary.py` | `status.py` | `status_summary` | codeteam |
| `sweep_backups.py` | `backups.py` | `sweep_backups` | codeteam |
| `teardown/cmd_teardown.py` | `teardown.py` | `cmd_teardown` | codeteam |
| `teardown/wait_for_exit.py` | `teardown.py` | `wait_for_exit` | codeteam |
| `trust/cmd_trust.py` | `trust.py` | `cmd_trust` | codeteam |
| `trust/launch_dirs.py` | `trust.py` | `launch_dirs` | codeteam |
| `trust/trust_folders.py` | `trust.py` | `trust_folders` | codeteam |
| `type_all/answer_exit_dialog.py` | `type_all.py` | `answer_exit_dialog` | type-all |
| `type_all/team_list.py` | `type_all.py` | `team_list` | type-all |
| `unowned_packages.py` | `packages.py` | `unowned_packages` | codeteam |
| `v55_mirror.py` | `worktrees.py` | `v55_mirror` | codeteam |
| `v55_provision.py` | `worktrees.py` | `v55_provision` | codeteam |
| `v55_req_finished.py` | `published.py` | `v55_req_finished` | codeteam |
| `v55_wo_finished.py` | `published.py` | `v55_wo_finished` | codeteam |
| `watch/_owning_session.py` | `watch.py` | `_owning_session` | codeteam |
| `watch/addressed_to.py` | `watch.py` | `addressed_to` | codeteam |
| `watch/cmd_roles.py` | `watch.py` | `cmd_roles` | codeteam |
| `watch/cmd_rotate.py` | `watch.py` | `cmd_rotate` | codeteam |
| `watch/cmd_watch.py` | `watch.py` | `cmd_watch` | codeteam |
| `watch/own_names.py` | `watch.py` | `own_names` | codeteam |
| `watch/watch_channels.py` | `watch.py` | `watch_channels` | codeteam |
| `watch_agent/child_state.py` | `transcript.py` | `child_state` | codeteam, watch-agent |
| `watch_agent/children_of.py` | `transcript.py` | `children_of` | codeteam, watch-agent |
| `watch_agent/dead_record.py` | `transcript.py` | `dead_record` | codeteam, watch-agent |
| `watch_agent/default_max.py` | `watch_agent.py` | `default_max` | watch-agent |
| `watch_agent/find_transcript.py` | `watch_agent.py` | `PROJECTS`, `find_transcript` | watch-agent |
| `watch_agent/helper_state.py` | `transcript.py` | `helper_state` | codeteam, watch-agent |
| `watch_agent/herdr_of.py` | `seats.py` | `herdr_of` | codeteam, watch-agent |
| `watch_agent/loop_module.py` | `lib/dan/program/session.py` | `loop_module` | codeteam, watch-agent |
| `watch_agent/records_of.py` | `transcript.py` | `records_of` | codeteam, watch-agent |
| `watch_agent/seat_of.py` | `seats.py` | `seat_of` | codeteam, watch-agent |
| `watch_agent/session_ended.py` | `seats.py` | `session_ended` | codeteam, watch-agent |
| `watch_agent/still_running.py` | `transcript.py` | `still_running` | codeteam, watch-agent |
| `watch_agent/text_of.py` | `transcript.py` | `text_of` | codeteam, watch-agent |
| `watch_agent/tool_calls.py` | `transcript.py` | `tool_calls` | codeteam, watch-agent |
| `watch_agent/waits_on.py` | `transcript.py` | `waits_on` | codeteam, watch-agent |
| `worktrees/_codegraph_exe.py` | `worktrees.py` | `_codegraph_exe` | codeteam |
| `worktrees/_constants.py` | `session.py` | `SKILLS_MARK` | codeteam |
| `worktrees/backup.py` | `worktrees.py` | `backup` | codeteam |
| `worktrees/bundle_settings.py` | `bundle.py` | `bundle_settings` | codeteam |
| `worktrees/ensure_branch.py` | `worktrees.py` | `ensure_branch` | codeteam |
| `worktrees/ensure_worktree.py` | `worktrees.py` | `ensure_worktree` | codeteam |
| `worktrees/fill_rule_template.py` | `bundle.py` | `fill_rule_template` | codeteam |
| `worktrees/foreign_claude.py` | `provision.py` | `foreign_claude` | codeteam |
| `worktrees/guard_push.py` | `worktrees.py` | `guard_push` | codeteam |
| `worktrees/install_bundle.py` | `bundle.py` | `install_bundle` | codeteam |
| `worktrees/link.py` | `provision.py` | `link` | codeteam |
| `worktrees/link_team_skills.py` | `provision.py` | `link_team_skills` | codeteam |
| `worktrees/make_session_folders.py` | `worktrees.py` | `make_session_folders` | codeteam |
| `worktrees/ours.py` | `provision.py` | `ours` | codeteam |
| `worktrees/provision_claude.py` | `provision.py` | `provision_claude` | codeteam |
| `worktrees/provision_refusal.py` | `provision.py` | `provision_refusal` | codeteam |
| `worktrees/relink_claude.py` | `provision.py` | `relink_claude` | codeteam |
| `worktrees/remember.py` | `worktrees.py` | `remember` | codeteam |
| `worktrees/seed_claude_home.py` | `bundle.py` | `seed_claude_home` | codeteam |
| `worktrees/sync_bundle_folder.py` | `bundle.py` | `sync_bundle_folder` | codeteam |
| `worktrees/unregister_codegraph.py` | `worktrees.py` | `unregister_codegraph` | codeteam |
| `share/codeteam_sync_lanes.py` | `lane_sync.py` | `sync_lanes_command` | direct |
| `share/codeteam_tmux_terminal_start.py` | `terminal_start.py` | `tmux_terminal_start` | direct |
