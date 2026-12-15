# W7a session migration

The assigned worktree is `dan-w7a` at `86fcd2d042`. This report covers the first half of the session files, the session entry and two shared jobs. No commits or pushes.

## Paths and resolution

The 146 removed Python files are listed below, grouped by destination. In the first column each stem is relative to `bin/land_v55/session/` and ends in `.py`. Each runtime destination is under `lib/dan/runtime/`. The last column lists the original `bin/codeteam` attributes. A dagger marks a companion program that uses the same loader but has its own namespace.

| Old stems | New module | Names |
| --- | --- | --- |
| `api_resume/retire_approved`, `api_resume/sweep_landed_worktrees` | `api_resume/accepted.py` | `sweep_landed_worktrees`, `retire_approved` |
| `api_resume/_build_dirs`, `api_resume/_lane_process`, `api_resume/_last_activity`, `api_resume/_someone_inside`, `api_resume/_unit_open`, `api_resume/_worktrees`, `api_resume/refresh_live_cwds` | `api_resume/activity.py` | `_lane_process`, `_worktrees`, `_unit_open`, `_someone_inside`, `refresh_live_cwds`, `_last_activity`, `_build_dirs` |
| `api_resume/sweep_landed_branches`, `api_resume/swept_request_backup`, `delete_github_copies` | `api_resume/branch_sweep.py` | `delete_github_copies`, `swept_request_backup`, `sweep_landed_branches` |
| `api_resume/branch_leftovers`, `api_resume/cmd_branch_audit`, `api_resume/git_error_line`, `api_resume/kept_branches`, `branch_refs` | `api_resume/branches.py` | `cmd_branch_audit`, `kept_branches`, `branch_refs`, `branch_leftovers`, `git_error_line` |
| `api_resume/_merged_idle_unit`, `api_resume/_remove_merged_unit`, `api_resume/_zone_zit_free`, `api_resume/sweep_builds_and_units` | `api_resume/builds.py` | `_zone_zit_free`, `_merged_idle_unit`, `_remove_merged_unit`, `sweep_builds_and_units` |
| `api_resume/newest_mtime`, `api_resume/remove_inside`, `api_resume/sweep_land_tmp`, `api_resume/sweep_orphan_worktrees`, `api_resume/sweep_scratchpads` | `api_resume/cleanup.py` | `newest_mtime`, `remove_inside`, `sweep_scratchpads`, `sweep_orphan_worktrees`, `sweep_land_tmp` |
| `api_resume/_has_own_change`, `api_resume/_landed`, `api_resume/_remove_wt` | `api_resume/removal.py` | `_landed`, `_has_own_change`, `_remove_wt` |
| `api_resume/_ledger_rows_for`, `api_resume/_remote_heads`, `api_resume/_request_branch`, `api_resume/drop_approved_request_branches`, `api_resume/drop_request_branches`, `api_resume/sweep_closed_requests` | `api_resume/requests.py` | `sweep_closed_requests`, `_request_branch`, `_remote_heads`, `drop_request_branches`, `_ledger_rows_for`, `drop_approved_request_branches` |
| `api_resume/api_error_stall`, `api_resume/cmd_compact_now`, `api_resume/resume_api_stalled` | `api_resume/resume.py` | `api_error_stall`, `resume_api_stalled`, `cmd_compact_now` |
| `api_resume/_constants` | `api_resume/settings.py` | `API_RESUME_LINE`, `SWEEP_BRANCH_KINDS`, `CRON_JOBS`, `SCRATCH_AGE_HOURS`, `LAND_TMP_AGE_HOURS`, `BUILD_DIRS`, `BUILD_IDLE_HOURS`, `REQUEST_BUILD_IDLE_HOURS` |
| `api_resume/branches_swept_by_loop`, `api_resume/cmd_sweep`, `api_resume/cmd_sweep_branches` | `api_resume/sweep.py` | `branches_swept_by_loop`, `cmd_sweep_branches`, `cmd_sweep` |
| `api_resume/cmd_wake`, `api_resume/cron_lock`, `api_resume/run_elsewhere` | `api_resume/wake.py` | `cmd_wake`, `run_elsewhere`, `cron_lock` |
| `api_resume/tm_exclude_team` | `backups.py` | `tm_exclude_team` |
| `check_manifests/main` | `check_manifests.py` † | `main` |
| `check_team/check`, `check_team/git`, `check_team/has_file`, `check_team/runner_checks`, `check_team/say` | `check_team/setup.py` † | `CATALOG`, `check`, `git`, `has_file`, `runner_checks`, `say` |
| `check_team/tool_versions` | `check_team/versions.py` † | `tool_versions` |
| `continue_tool/last_lines_above_box`, `continue_tool/log`, `continue_tool/main`, `continue_tool/owner_refused`, `continue_tool/stopped`, `continue_tool/teams` | `continue_tool.py` † | `LOG`, `log`, `teams`, `stopped`, `TAIL`, `last_lines_above_box`, `owner_refused`, `ERROR`, `SESSION`, `STATE`, `MAX_PER_HOUR`, `main` |
| `doors/_in_lane`, `doors/_worktree_of`, `doors/cmd_accept`, `doors/cmd_remove_worktree`, `doors/cmd_sweep_accepted` | `doors/accept.py` | `cmd_sweep_accepted`, `_worktree_of`, `_in_lane`, `cmd_accept`, `cmd_remove_worktree` |
| `doors/_constants`, `doors/changed_paths`, `doors/check_feature`, `doors/feature_rec`, `doors/lane_worktree`, `doors/refuse_if_landing`, `doors/require_clean`, `doors/require_record`, `doors/tier_worktree`, `doors/unit_worktree`, `doors/walls_refusals` | `doors/checks.py` | `lane_worktree`, `unit_worktree`, `tier_worktree`, `require_clean`, `require_record`, `OWN_TRAILERS`, `FEATURE_RE`, `FEATURE_TRAILER`, `FEATURE_SUBJECT`, `LANE_TRAILER`, `check_feature`, `feature_rec`, `changed_paths`, `walls_refusals`, `refuse_if_landing` |
| `doors/cmd_approve`, `doors/cmd_backup`, `doors/cmd_retire`, `doors/cmd_squash`, `doors/cmd_unit` | `doors/features.py` | `cmd_unit`, `cmd_squash`, `cmd_backup`, `cmd_approve`, `cmd_retire` |
| `doors/cmd_discard`, `doors/cmd_integrate`, `doors/cmd_promote`, `doors/read_picks` | `doors/integration.py` | `cmd_integrate`, `read_picks`, `cmd_promote`, `cmd_discard` |
| `doors/cmd_pull_down`, `doors/cmd_push_up`, `doors/warm_exchange` | `doors/push.py` | `warm_exchange`, `cmd_push_up`, `cmd_pull_down` |
| `doors/cmd_ready`, `doors/cmd_register`, `doors/ready_names`, `doors/ready_text`, `doors/require_ready`, `doors/step_source` | `doors/ready.py` | `ready_text`, `ready_names`, `require_ready`, `step_source`, `cmd_register`, `cmd_ready` |
| `doors/carried_trailers`, `doors/merge_into`, `doors/originals`, `doors/push_range`, `doors/squash_message`, `doors/squash_onto`, `doors/unit_provenance` | `doors/squash.py` | `originals`, `push_range`, `carried_trailers`, `squash_message`, `squash_onto`, `merge_into`, `unit_provenance` |
| `git/_git_env`, `git/branch_exists`, `git/checkout_of`, `git/clean_git_locks`, `git/commit_tree`, `git/common_dir`, `git/flat`, `git/git`, `git/head_branch`, `git/is_dirty`, `git/move_branch`, `git/out`, `git/ref_exists`, `git/repo_name_of`, `git/short` | `git.py` | `_git_env`, `git`, `out`, `clean_git_locks`, `common_dir`, `branch_exists`, `ref_exists`, `is_dirty`, `checkout_of`, `move_branch`, `commit_tree`, `short`, `flat`, `head_branch`, `repo_name_of` |
| `guides/cmd_link_guides` | `guides.py` | `cmd_link_guides` |
| `init/claude_settings_missing`, `init/hand_step_missing`, `init/mission_missing`, `init/repo_access_missing` | `init/checks.py` | `mission_missing`, `repo_access_missing`, `claude_settings_missing`, `hand_step_missing` |
| `init/cmd_init` | `init/create.py` | `cmd_init` |
| `detached_on_base`, `init/init_plan`, `init/land_entries`, `init_tiers`, `init_worktrees`, `lane_start` | `init/plan.py` | `land_entries`, `init_plan`, `detached_on_base`, `lane_start`, `init_tiers`, `init_worktrees` |
| `init/add_docs_seat`, `init/add_herdr_team`, `init/halt_new_team`, `init/install_catalog`, `init/make_designer_home`, `init/run_check_team`, `init/run_land_entries`, `init/trust_step` | `init/provision.py` | `install_catalog`, `make_designer_home`, `halt_new_team`, `run_check_team`, `run_land_entries`, `add_herdr_team`, `trust_step`, `add_docs_seat` |
| `codegraph_run`, `cut_base` | `planning.py` | `codegraph_run`, `cut_base` |
| `api_resume/approval_mode`, `api_resume/history_problem`, `api_resume/review_mode` | `policy.py` | `approval_mode`, `review_mode`, `history_problem` |
| `designer_landing`, `land_template`, `landing_note`, `landing_promotion_v55` | `roles_landing.py` | `land_template`, `landing_note`, `landing_promotion_v55`, `designer_landing` |
| `land_module` | `bin/land_v55/session/_tool_load.py` and the cache in `bin/codeteam` | `land_module` lazily loads the W8 executable once per session |
| `check_manifests/load` | `bin/land_v55/session/_tool_load.py` † | `load` constructs both program readers when main runs |
| `api_resume/_constants` (per-load values) | `bin/codeteam` | `API_RESUME_PER_RUN`, `LAUNCH_AGENTS`, `_CWDS`, `_REMOTE_HEADS` |

- `bin/land_v55/session/__init__.py` lost its file registry and bind. `bin/codeteam` imports the migrated jobs and constants, and uses `functools.partial` to supply per-load ports. `dan.manifest.landing` still supplies `landing`, `land_v55` and `landing_branch`.
- `lib/dan/program/runtime.py` constructs the process, clock, file and history services for `lib/dan/runtime/ports.py`. The latter declares the W7b operations. `lib/dan/runtime/storage.py` contains shared file operations.
- `share/codeteam_detached_wo_branches.py` → `lib/dan/runtime/detached.py`. `share/codeteam_tm.py` → `lib/dan/runtime/backups.py` and `lib/dan/adapters/backup.py`. The old Time Machine path still composes the public operations for the W8 entry. Both moved shared jobs retain the shared lane.
- `bin/land_v55/session/_tool_load.py` now imports the three migrated companion programs’ jobs. Check-team gets its catalog location from the program. Continue gets its session name, log and state paths there. No migrated logic reads a host or loads program files.
- `tests/program/test_session_names.py` pins all 362 original names. This is the entire former FILES export set plus the three manifest helpers, including indirect readers. The program test also verifies the exact subprocess arguments for CodeGraph and for deleting both types of remote ref.

## Simultaneous work

Of 362 session attributes, 142 come from runtime imports and partials, four hold program state, one loads land and three come from the manifest package. The 212 W7b names below must remain available until their imports are joined. W7b's current modules require a live namespace at class definition time and during calls. The remaining source loader in `_tool_load.py` is limited to those sources and the unmoved companion tools. W7b's role and Jin 1.x readers are unchanged. Remove this loader when the other half is joined.

| W7b source section | Names still loaded by the program |
| --- | --- |
| `launch` | `say_zone_fallback`, `TERMINAL_LAUNCH_MIN_INTERVAL_SECONDS`, `_terminal_launch_lock`, `_last_terminal_launch`, `AUTO_MODE_ENVIRONMENT`, `reserve_terminal_launch_slot`, `transcript_exists`, `transcript_here`, `resume_here`, `session_live`, `launch_target`, `launch_flags`, `launch_exports`, `launch_settings`, `write_launch_script`, `cmd_launch`, `osa`, `windows_mode`, `window_for`, `tmux`, `tmux_setup`, `tmux_attached`, `tmux_add`, `open_terminal`, `write_restart_file` |
| `main` | `main` |
| `manifest` | `_TeamSessions`, `_TeamTiers`, `_TeamPaths`, `Team`, `load_json`, `save_json`, `tool_version`, `_TEAM_LOCK`, `release_team_lock`, `load_team`, `resolve_base`, `discover_lanes`, `lane_repo`, `lane_branch`, `lane_wt`, `_zone_folder_lane`, `zone_fallback`, `lane_cwd`, `lane_ledger_dir` |
| `output` | `say_line`, `warn` |
| `pins` | `cmd_repin` |
| `roles` | `coord_name`, `render`, `process_owner`, `land_cmd`, `docs_model`, `history_words`, `common_values`, `PROCESS_RULE`, `PROCESS_RULE_NO_OWNER`, `PROCESS_RULE_CODETEAM`, `LAND_ORC_BULLETS`, `LAND_ORC_BULLETS_V55`, `LAND_ORC_APPROVAL_V55`, `LAND_ORC_FINDINGS_V55`, `LAB_LAND_ORC_BULLETS`, `CCJIN`, `deciders`, `ready_recipients`, `tier_recipient`, `base_recipients`, `branch_rows`, `lab_lands`, `land_role_values`, `approval_role_values`, `land_orc_bullets`, `landing_promotion`, `promotion_text`, `retire_todo_step`, `folders_section`, `sync_lanes`, `runs_ccjin`, `ccjin_values`, `render_roles` |
| `runtime` | `_RT`, `IDLE_SENDER`, `COMPACT_AFTER_H`, `EXIT_AFTER_H`, `LAUNCH_GRACE_MIN`, `PATROL_IDLE_MIN`, `PATROL_DEAD_MIN`, `WAIT_STAGE`, `SWAP_IDLE_MIN`, `_rt`, `registry_file`, `registry_txn`, `launched_claude`, `settle_launching`, `transcript_of`, `cmd_procreg`, `session_channel`, `last_activity`, `typed_off`, `type_into`, `owned_pane`, `type_checked`, `idle_reply`, `put_to_sleep`, `_order_age_min`, `_landing_holds`, `lead_states`, `_row_waits`, `lane_states`, `lane_work`, `transcript_quiet_min`, `done_quiet_min`, `oldest_waiting`, `swap_out`, `_lead_paths`, `cmd_patrol`, `cmd_tick` |
| `say` | `chan_key`, `session_of`, `peer_inbox`, `drop`, `deliver`, `post`, `forward_link`, `cmd_say` |
| `sleep` | `waiting_files`, `tab_of`, `live_tabs`, `cmd_nudge`, `await_file`, `awaited`, `cmd_await`, `tell_waiting_lanes`, `waiting_for`, `cmd_sleep` |
| `snapshots` | `cmd_snapshot`, `cmd_drop` |
| `status` | `detached_worktrees`, `cmd_status` |
| `teardown` | `wait_for_exit`, `cmd_teardown` |
| `top level` | `session_path_head`, `session_env`, `seat_files`, `v55_mirror`, `local_leftovers`, `patrol_preamble`, `remote_backup_warning`, `v55_provision`, `preflight_lookup`, `preflight_lookup_cli`, `status_summary`, `unowned_packages`, `refuse_unowned_packages`, `sweep_backups`, `plan_record_path`, `record_plan`, `receipt_path`, `plan_findings`, `plan_walls`, `plan_check`, `refuse_landing_checkout`, `read_published_rows`, `published_wos`, `published_times`, `v55_wo_finished`, `v55_req_finished` |
| `trust` | `launch_dirs`, `trust_folders`, `cmd_trust` |
| `watch` | `watch_channels`, `own_names`, `cmd_roles`, `addressed_to`, `_owning_session`, `cmd_watch`, `cmd_rotate` |
| `watch_agent` | `records_of`, `text_of`, `tool_calls`, `children_of`, `child_state`, `waits_on`, `still_running`, `loop_module`, `seat_of`, `herdr_of`, `session_ended`, `dead_record`, `helper_state` |
| `worktrees` | `remember`, `guard_push`, `ensure_branch`, `ensure_worktree`, `_codegraph_exe`, `unregister_codegraph`, `backup`, `link`, `SKILLS_MARK`, `link_team_skills`, `ours`, `foreign_claude`, `provision_refusal`, `provision_claude`, `relink_claude`, `make_session_folders`, `fill_rule_template`, `sync_bundle_folder`, `bundle_settings`, `install_bundle`, `seed_claude_home` |

### Cross-worker call sites

These are the operations still reached through the program, grouped by runtime module. The line numbers identify the calls in this worktree.

| Runtime module | W7b names and lines |
| --- | --- |
| `api_resume/accepted.py` | `lane_wt:79,93`, `load_team:58`, `release_team_lock:67`, `save_json:63`, `say_line:42,44,48,54,149` |
| `api_resume/branch_sweep.py` | `load_json:109`, `say_line:179,184,192,210,215`, `sweep_backups:156`, `v55_req_finished:160`, `warn:54` |
| `api_resume/branches.py` | `lane_branch:124`, `load_team:148`, `local_leftovers:55`, `published_times:104`, `v55_mirror:59`, `v55_req_finished:44`, `v55_wo_finished:43` |
| `api_resume/builds.py` | `lane_wt:29`, `say_line:35,58,65,167` |
| `api_resume/cleanup.py` | `_rt:82`, `load_json:70,71`, `registry_file:70`, `say_line:63,94,114`, `session_live:83` |
| `api_resume/removal.py` | `say_line:16,25,27` |
| `api_resume/requests.py` | `lane_ledger_dir:24,157`, `lane_wt:156`, `load_team:120`, `release_team_lock:125`, `save_json:124`, `say_line:80,82,96,102`, `sweep_backups:74`, `v55_req_finished:74,144` |
| `api_resume/resume.py` | `_rt:43`, `load_json:38,82`, `load_team:80`, `registry_file:37,82`, `save_json:71`, `say_line:60,65,69,93,95,102,108`, `type_checked:67,92,105`, `typed_off:58` |
| `api_resume/sweep.py` | `IDLE_SENDER:97,100`, `lane_ledger_dir:32`, `lane_wt:29`, `load_json:91`, `load_team:27,115`, `post:97,100`, `save_json:103`, `say_line:68,73,88` |
| `api_resume/wake.py` | `_rt:60`, `done_quiet_min:63`, `launch_target:77`, `load_json:26,42,49`, `load_team:24`, `oldest_waiting:43`, `registry_file:14,26,31,42,49,54,91`, `registry_txn:81`, `say_line:73,80`, `settle_launching:25`, `swap_out:71`, `waiting_files:51` |
| `doors/accept.py` | `load_team:50,91,127,138`, `registry_file:129,130`, `say_line:105` |
| `doors/checks.py` | `lane_wt:38` |
| `doors/features.py` | `backup:56,66`, `ensure_worktree:32`, `load_team:26,43,61,71,92`, `provision_claude:33`, `save_json:37,86,100` |
| `doors/integration.py` | `backup:88,122,160`, `base_recipients:123`, `load_team:27,101,136`, `post:89,123,129,161`, `save_json:86,119,159`, `tier_recipient:89,161` |
| `doors/push.py` | `backup:70`, `coord_name:83,85,87,89`, `load_team:39,104,123`, `post:83,85,89`, `save_json:81`, `say_line:117`, `tell_waiting_lanes:87`, `tool_version:77,78` |
| `doors/ready.py` | `backup:58`, `deciders:67,68,93`, `load_team:21,63`, `post:74`, `ready_recipients:74`, `save_json:56` |
| `doors/squash.py` | `warn:97` |
| `git.py` | `say_line:104` |
| `guides.py` | `coord_name:31`, `lane_wt:18`, `load_team:14`, `say_line:22,25,28,35` |
| `init/create.py` | `backup:96`, `discover_lanes:44`, `ensure_branch:92,93`, `ensure_worktree:95,116,128`, `lane_branch:116`, `lane_cwd:118`, `lane_repo:117`, `lane_wt:114,139`, `link:131,143,146`, `load_json:42,156`, `make_session_folders:103,121`, `provision_claude:101,122`, `refuse_unowned_packages:39`, `render_roles:161`, `save_json:85,123,159,160`, `say_line:110,132,168`, `seed_claude_home:82`, `v55_provision:34`, `warn:41,108`, `write_restart_file:162` |
| `init/plan.py` | `land_cmd:135`, `lane_branch:62`, `lane_wt:62` |
| `init/provision.py` | `land_cmd:105,115`, `launch_dirs:126`, `say_line:37,39,50,52,54,65,76,89,127,129`, `trust_folders:126` |
| `roles_landing.py` | `history_words:92,133`, `land_cmd:76,119` |

- The program supplies W8’s `bin/land_v55/zone_folders.py::zone_folders` to `api_resume/builds.py::sweep_builds_and_units`. The entry keeps `land_module` for W7b plan-check. The program resolves W7b's `loop_module("plugin_ports").register` for `init/provision.py::add_herdr_team`. The manifest checker asks both entry points for `Team` and the session for `history_problem`.
- `check_team/setup.py::check` uses W7b's `package_checks` and `record_ignore_checks` through the companion program. Continue receives v2's `open_team` and `open_panes`, screen operations and `identity_refused` there.
- `bin/codeteam-land` still imports `codeteam_tm` for W8's `ensure_ccwuji_repo`, `ensure_zone_folder`, `integration_folder`, `wo_cut_folder`, `core/recheck/itest_checkout`, `core/validation/install_land_check` and `core/wo_trees/wo_cut_git`. The merge can remove that composition file after these readers switch. W8's `core/validation/restart_targets.py` already detects Python changes anywhere under `lib/dan/` outside testing and layers.
- W7b's `main/main.py` and `launch/tmux_add.py` own the remaining share moves for sync-lanes and tmux startup.

## Consolidation and Ting

- The session and v2 Git adapter use `dan.paths.git.session_git_path` for git-lfs lookup. Sweep uses one worktree reader. Checkout and lane acceptance use one branch-to-worktree parser. Acceptance and branch sweep share the changed-file comparison while retaining each caller’s Git error behavior. Push-up and approve share one detached sweep launch.
- The Dec 13 Ting list has no candidate in the assigned production files. Zero-based candidate 76 was the pair of fake command runners in `tests/unit/land-check-team.py`. The cases now use one `FakeProc` setup. Candidate 77 was the duplicate path probes in the same file. Both probes were removed in favor of `FakeFiles`.
- The initialization tests use the existing root `shared_files` fixture. Candidate 43 concerns W7b's tmux and patrol fixtures plus `tests/runtime/conftest.py`. Those files are unchanged here.
- The layer allowlist lost five obsolete TOML exceptions. Each new package has a CONDITIONS file. The process and file contracts exercise the real and fake implementations. The sticky-exclusion contract substitutes the native library boundary, so no Time Machine settings are changed.

## Verification

Counts are passed / skipped / failed / errors. The comparison comes from the merged column of [W6](w6-merge.md#verification). The integration group has only a list of seven known failures from the assignment. I used Homebrew Python 3.15 at the worktree root with `CODETEAM_MANIFEST=` and selected the integration group explicitly for its separate run. Layers overlap unit, and the integration directory overlaps the ordinary zone run. Counts include targeted rechecks, described below.

| Suite | W6 | W7a |
| --- | ---: | ---: |
| tests/program | 144 / 0 / 0 / 0 | 146 / 0 / 0 / 0 |
| tests/runtime | 2820 / 26 / 10 / 19 | 2822 / 26 / 10 / 19 |
| zone/tests | 1322 / 340 / 1 / 0 | 1322 / 340 / 1 / 0 |
| zone/tests/integration (integration group) | 7 known failures | 398 / 0 / 16 / 0 |
| v2/tests | 1900 / 241 / 0 / 0 | 1900 / 241 / 0 / 0 |
| tests/unit | 1341 / 0 / 0 / 0 | 1341 / 0 / 0 / 0 |
| tests/zone | 887 / 74 / 0 / 0 | 887 / 74 / 0 / 0 |
| tests/buildq | 372 / 0 / 0 / 0 | 372 / 0 / 0 / 0 |
| tests/buildq_program | 11 / 0 / 0 / 0 | 11 / 0 / 0 / 0 |
| lib/dan/contracts/*.py | 329 / 13 / 0 / 0 | 337 / 13 / 0 / 0 |
| layers | 67 / 0 / 0 / 0 | 67 / 0 / 0 / 0 |

- The runtime pass stopped at 585 seconds after 1,474 outcomes. I matched the progress markers to collected pytest IDs, then ran the other 1,403 in separate groups of 699, 626 and 78. An attempted combined collection of the latter two groups hit conflicting conftest imports before running cases. Separate collections resolved it. Six initial failures passed after removing an obsolete home patch in the catalog tests and moving time and path patches in the shell cases to the injected clock and files. The remaining 10 failures and 19 errors match [the W6b list](w6b-share.md#cases-requiring-the-external-environment) by full node ID and status, all in `test_v55_owner_gate.py` (process discovery and tmux). The timed run did not emit the individual tracebacks. Two new backup tests passed.
- The ordinary zone run again saw 0.0 GiB in `test_disk_free_gib_on_worktree`. Its real disk probe needs an unrestricted run.
- The unit run also passed 17 subtests. The four explicitly selected, nonstandard filenames in tests/unit (`cron-run-elsewhere.py`, `detached-wo-branches.py`, `land-check-team.py`, `sweep-land-tmp.py`) passed 21 cases and eight subtests. The direct cron lookup and detached-base tests passed all 13 cases after switching to shared fakes. The cron dispatch case still exercises W7b's executable. Tests of W7b's real branch decisions and role text still use the session entry, as do command and program integration tests.
- The detached branch and Time Machine integration files passed three cases. The final executable loader, history refusal, name resolution and manifest entry recheck passed 12 cases. There are no changes to existing tests/program files or goldens.
- Against 4,479 prospective files (including new paths, omitting deleted paths), the owner check found zero overlaps and 164 unowned outside lib and v2. All eight interface documents matched after regenerating the shared document. I used empty fixture teams and launchd roots to avoid live configuration. The layer check passed all 67 cases with five fewer exceptions. A source check across 41 runtime Python files found no missing internal port arguments or changed original argument names. Ruff's undefined-name, duplicate-definition and unused-import checks and `git diff --check` passed.
- Program first returned 144 passes and two 30-second child-process timeouts. `test_review_record_loads_zone_tool` passed on retry. `test_detached_zone_fallback` timed out twice more, and a separate timed probe completed in 34.56 seconds with a settled job, zero exit and the expected log. The unchanged pytest case then passed in 25.41 seconds. The final result counts each case once.
- The v2 pass stopped at 585 seconds with 353 passes and 139 skips. The non-overlapping continuations had 1,452 passes and 19 skips, 92 passes and 83 skips, then three passes for the remaining `test_deck_middle.py` IDs. Together they account for all 2,141 collected cases.
- Direct tests for lane starts, promotion refusal and request branch parsing now import the runtime functions. The three affected files passed 26 cases together. Program and manifest checking share one executable loader and preserve the two different module-registration policies.
- The integration group stopped at 585 seconds after 350 passes and 15 failures. The remaining 49 cases had 48 passes and one failure. The seven known main failures recurred in `folder_seed` (three), `g9_ccjin` (two), `publish_tells_dependents` and `tool_check_records_request[paths]`. The other nine are the disk probe above and all eight cases in `test_land_v55_folder_widen_ccwuji_real.py`. In the focused rerun all eight stopped at Wuji folder creation with exit 3 and the diagnostic `free disk 0 bytes is under the floor of 10000000000 bytes`. No disk check, assertion, timeout or floor was relaxed.
- Contracts stopped at 585 seconds with 19 passes. All eight remaining Jin cases passed together, including the 61-case batch against the installed executable. The remaining contracts had 310 passes and 13 skips. The eight additional passes over W6 include paired adapter and fake cases.
