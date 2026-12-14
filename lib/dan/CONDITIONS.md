- Pytest finds the shared plugin in the current checkout — tests/unit/test_dan_layers.py::test_plugin_loaded
- Sparse zone folders collect tests before check covers are added — tests/program/test_sparse_zone.py::test_sparse_zone_collects
- Every Dan package declares its kind and obeys the layer table — tests/unit/test_dan_layers.py::test_dan_layers
- Outside test folders, module names match neither Dan nor pytest test patterns — tests/unit/test_dan_layers.py::test_runtime_module_names
- A package without a kind fails the check — tests/unit/test_dan_layers.py::test_missing_kind
- Static checks accept lower imports without executing package code — tests/unit/test_dan_layers.py::test_allowed_import
- A forbidden adapter import names its location, both kinds and the repair — tests/unit/test_dan_layers.py::test_forbidden_import
- Dynamic Dan imports and computed loader paths require an exact exception — tests/unit/test_dan_layers.py::test_dynamic_import
- Logic imports only lower logic in a shared chain — tests/unit/test_dan_layers.py::test_logic_order
- Logic roots cannot import their successors or peers — tests/unit/test_dan_layers.py::test_logic_roots_are_independent
- Logic refuses third-party dependencies — tests/unit/test_dan_layers.py::test_third_party_import
- An adapter may use data, pure and any port, never another adapter — tests/unit/test_dan_layers.py::test_adapter_uses_ports
- An exception covers only its specified file, line and import — tests/unit/test_dan_layers.py::test_allowlist_matches_only_the_named_edge
- An exception must still match a violation — tests/unit/test_dan_layers.py::test_stale_allowlist
- Only runtime Python changes under lib/dan restart loops, landing runners and buildq — tests/unit/land-v52-restart.py::test_restart_targets
- Wave notes grant no import exceptions — tests/unit/test_dan_layers.py::test_wave_notes_cannot_allow_an_import
- Contract tests use pytest and receive implementations from the test entry point — tests/unit/test_dan_layers.py::test_contract_dependencies
- Only the matching program module supplies a contract’s pytest fixtures — tests/unit/test_dan_layers.py::test_contract_plugin

## Owed

The layer check scans `lib/dan`. The following modules under `v2/codeteam2` still import
`codeteam2.program`. Their waves must inject the remaining dependencies and retire the program's
`team.t` binding once the last v1 caller moves.

- W3c owns `scheduler/clean_idle_lane.py`, `scheduler/runtime_backup.py`, `scheduler/runtime_backup_branches.py`,
  `scheduler/_dead_helpers.py`, `scheduler/waiting_helpers.py`, `scheduler/runtime_tick.py` and `scheduler/runtime_patrol.py`.
- W3d owns `deck/collect/_load_team.py`, `deck/collect/_no_git.py`, `cli/__init__.py`, `cli/cmd_await.py`,
  `cli/cmd_halt.py`, `cli/cmd_say.py`, `cli/cmd_launch.py`, `cli/cmd_up.py`, `cli/cmd_status.py`,
  `plugin/cmd_questions.py` and `plugin/cmd_say.py`.

The only flat module left for W3c is `start_or_hold.py`. Both callers are scheduler methods
(`scheduler/start.py` and `scheduler/runtime_tick.py`). Its decisions already use `dan.policy`.

W3c still reaches the v1 session library through `dan.adapters.patrol.SessionLedger` in
`codeteam2.program`. The remaining dependencies are

- `begin_round` resets v1's `_CWDS` cache. `someone_inside` and `last_activity` read `_someone_inside` and `_last_activity`.
- `lane_states` reads v1's `lane_states`, `has_rows` reads `lane_work` and `ledger_dir` uses `lane_ledger_dir`.
- `lead_paths`, `landing_holds` and `awaited` use `_lead_paths`, `_landing_holds` and `awaited`.
- `branch_leftovers` takes the local, remote and unmirrored lists from v1's `branch_leftovers`.

Both Git adapters in `codeteam2.program` copy the environment at import. The session adapter also
fills in missing Git search paths then. Later changes to PATH or Git variables do not reach either
adapter until the process restarts.
