- The zone-tool entry builds its dependencies without changing command output or status — tests/program/test_entry_points.py::test_entry_point
- A detached fallback can import the package and write its record — tests/program/test_child_entries.py::test_detached_zone_fallback
- Review recording works through the hook's package imports — tests/runtime/integration/test_zone_guard_review_record.py::test_review_record
- Under the system PATH, owned globs and the syntax checker preserve status and output — tests/zone/integration/test_zone_cli.py::test_zone_tool_under_system_path
- The queue launcher leaves the runner under init — tests/zone/validation/test_queue_runner_parent.py::test_runner_parent_is_init
- Make preserves arguments and test keys under both Makefile arrangements — tests/zone/integration/test_make_arguments.py::test_make_arguments
- Nested make preserves ownership through repeated record lookups — tests/zone/validation/test_make_records.py::test_make_record_sequence
- Make distinguishes waiting, failed tests and an empty Jin selection — tests/zone/validation/test_make_job.py::test_make_queue_results
- Widening uses the installed Wuji and Homebrew Git even when PATH omits them — tests/zone/integration/test_widen_record.py::test_widen_needed_after_narrow
- Claude settings keep their script names, arguments, output and exit codes — tests/program/test_entry_points.py::test_entry_point
- The review entry loads the checkout’s zone recorder — tests/program/test_service_entries.py::test_review_record_loads_zone_tool
- The child holds the warm lock through make and releases it after the final log line — zone/tests/validation/test_hook_worktree.py::test_detached_warm
- The push gate uses Homebrew Python and preserves the decision and audit on import failure — tests/program/test_hook_entries.py::test_push_entry
- The worktree entries create and remove a clean marked checkout with /usr/bin first — tests/program/test_hook_entries.py::test_worktree_entries
- Metrics prints the status and appends the event with /usr/bin first — tests/program/test_hook_entries.py::test_metrics_entry

## Scheduler

- The mirror job verifies existing heads, retries failed pushes separately and runs the sweep last — v2/tests/integration/test_mirror_program.py::test_mirror_job
- The disk probe runs on the supplied process port and a failed launch skips the sample — v2/tests/test_loop_program.py::test_disk_probe_uses_runtime_process_port

## Session

- The path-loaded API stall check uses the local bounded transcript reader — tests/runtime/integration/test_v55_run_sh_ct_cases.py::test_api_error_timestamp
- The checkout plugin selects only the requested test kind — zone/tests/integration/test_codeteam_kinds_pytest.py::test_selected_kind_runs_only_its_tests
- Push-up fails closed if the ownership reader is unavailable — tests/runtime/test_walls_refusals.py::test_missing_module_reports_only_share
- The landing entry binds its own checkout’s launch service — tests/unit/land-v52-service.py::test_imports_launchd_from_own_checkout
- Land binds command reads, queue lookups and the shared itest lock before executing fragments — tests/unit/land-v55-share-bindings.py::test_landing_command_bindings

## Landing history

- Every history attribute read by an exec section or a host-bound module resolves in a fresh land entry — tests/program/test_land_history.py::test_land_history_names
