## Owed

The scheduler receives the patrol ledger and seat source as ports. In the program,
`dan.adapters.team.LegacySeats` binds the session inbox lookup. The remaining v1 dependencies
of `dan.adapters.patrol.SessionLedger` are

- `begin_round` resets v1's `_CWDS` cache. `someone_inside` and `last_activity` read `_someone_inside` and `_last_activity`.
- `lane_states` reads v1's `lane_states`, `has_rows` reads `lane_work` and `ledger_dir` uses `lane_ledger_dir`.
- `lead_paths`, `landing_holds` and `awaited` use `_lead_paths`, `_landing_holds` and `awaited`.
- `branch_leftovers` takes the local, remote and unmirrored lists from v1's `branch_leftovers`.

Both Git adapters in `codeteam2.program` copy the environment at import. The session adapter also
fills in missing Git search paths then. Later changes to PATH or Git variables do not reach either
adapter until the process restarts.
