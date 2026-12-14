- The root conftest registers dan.testing with kind testing — tests/unit/test_dan_layers.py::test_plugin_loaded
- The plugin may use data, pure, ports, fakes and contracts, never adapters or logic — tests/unit/test_dan_layers.py::test_testing_dependencies

## buildq

- A queue scenario shares one fake clock, process table, file store and launch service — tests/buildq/scenarios/test_scheduling.py::test_run_lifecycle
- Both job installers can observe the plist at each retirement — tests/buildq/watchdog/test_watchdog_install.py::test_install_retires_suffixed_old_job

## team and lists

- Team fixtures supply isolated session, filesystem and clock inputs — v2/tests/test_team_ports.py::test_state_lock_and_update
- Task fixtures set ages relative to one observation time — v2/tests/test_cmd_lists.py::test_integration_lists
- Patrol reads the same lane records and paths as the seat source — v2/tests/test_patrol_task_lists.py::test_integration_patrol_task_list_exceptions

## hooks

- Hook fixtures isolate event state and fake storage — tests/runtime/integration/test_zone_guard_hook_wiring.py::test_run_hook_matches_subprocess
- A linked request fixture carries separate base, index, working contents and receipts — tests/runtime/integration/test_zone_guard_shell_writes.py::test_shell_writes
- The fake and real hook replays share the same table inputs and expectations — zone/tests/validation/test_hook_decisions.py::test_hook_decision
