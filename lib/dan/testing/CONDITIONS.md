- The root conftest registers dan.testing with kind testing — tests/unit/test_dan_layers.py::test_plugin_loaded
- The plugin may use data, pure, ports, fakes and contracts, never adapters or logic — tests/unit/test_dan_layers.py::test_testing_dependencies
- The zone checkout fixture keeps file edits and the fake Git working tree in sync — tests/zone/unit/test_commit_record.py::test_change_is_not_clean
- Copying a receipt project excludes Git maintenance locks — tests/zone/unit/test_receipt_team.py::test_team_copy_excludes_git_lock
- Inline, multiline and home-relative manifests select the same lane through Make and the fake checkout — tests/zone/unit/test_zone_tool_ccjin_make.py::test_zone_test_one_via_jin

## buildq

- A queue scenario shares one fake clock, process table, file store and launch service — tests/buildq/scenarios/integration/test_scheduling.py::test_run_lifecycle
- Both job installers can observe the plist at each retirement — tests/buildq/watchdog/integration/test_watchdog_install.py::test_install_retires_suffixed_old_job

## team and lists

- Team fixtures supply isolated session, filesystem and clock inputs — v2/tests/test_team_ports.py::test_state_lock_and_update
- Task fixtures set ages relative to one observation time — v2/tests/test_cmd_lists.py::test_integration_lists
- Patrol reads the same lane records and paths as the seat source — v2/tests/test_patrol_task_lists.py::test_integration_patrol_task_list_exceptions

## patrol and launch

- Independent worktree histories preserve commit times and the common observation time — v2/tests/test_own_work_time.py::test_own_work_time
- The stagger clock records each requested delay — v2/tests/test_up_start.py::test_up_start_after_observation
- Shared transcript records cover original and resumed helper prompts — v2/tests/test_quiet_judges_lanes.py::test_open_work_order_leads
- Launch, up and wake share staggered observations and start timestamps — v2/tests/integration/test_wake_run_launch.py::test_wake_launch_survives_five_consecutive_held_starts

## hooks

- Hook fixtures isolate event state and fake storage — tests/runtime/integration/test_zone_guard_hook_wiring.py::test_run_hook_matches_subprocess
- A linked request fixture carries separate base, index, working contents and receipts — tests/runtime/integration/test_zone_guard_shell_writes.py::test_shell_writes
- Guard decisions use a common table of inputs and expectations — zone/tests/test_zone_guard_decisions.py::test_zone_decision

## Scheduler

- Scripted pane observations and a private mailbox preserve prompt order across polls — v2/tests/test_scheduler_run.py::RealTickRunTests::test_run_delivers_three_due_messages_in_three_ticks_with_quick_pauses

## Deck and commands

- Fake command and plugin inputs share the scheduler machine — v2/tests/test_plugin_layer.py::PluginTests::test_startup_brings_back_autostart_teams_only
- Reusable snapshots reproduce the deck's expected rows — v2/tests/test_deck_render.py::test_each_screen_row_shows_its_facts_and_colours
- Queue cleanup captures detached shell arguments without executing them — tests/unit/test_codeteam_stale_targets.py::StaleTargetsTests::test_one_background_removal_per_root_with_quoted_trash_path
- Command reads follow the fake checkout through merges and detached HEAD — tests/unit/test_codeteam_unlanded_commits.py::test_a_merged_branchs_commits_count_and_the_merge_does_not

## Landing history

- The in-memory request fixture keeps the zone tip unchanged until join succeeds — zone/tests/test_codeteam_ccwuji_requests.py::test_join
- The command fixture observes each wait policy on the fake process port — zone/tests/test_codeteam_ccwuji_seams.py::test_narrow_folder
- Linked history fixtures expose Wuji publication through local and remote Git refs — zone/tests/test_codeteam_ccwuji_history.py::test_publish

## Landing review

- The team and ports share the same in-memory work orders, findings and queue — tests/unit/test_landing_review_records.py::test_set_release_waits_for_every_member
- The set fixture can represent membership in the log or only in old records — tests/unit/test_landing_review_sets.py::test_a_sets_commits_before_its_last_are_inner
- Landing tests can observe direct collaborators against one fake disk and clock — tests/unit/test_land_queue_journal.py::test_checkout_and_result_hold_the_itest_lock
## Runtime

- Session commands, owned children and patrol observations share the fixture clock and files — lib/dan/contracts/test_patrol.py::test_lane_evidence
- The slot watch observes a private process list and preserves the tool exit — tests/program/test_child_entries.py::test_slot_child
- A private Git checkout, Make probe, unavailable runner and build tool exercise detached execution — tests/program/test_child_entries.py::test_detached_zone_fallback
- Pytest and its children use the session temporary directory for bytecode — tests/unit/test_dan_layers.py::test_bytecode_stays_in_pytest_temp
