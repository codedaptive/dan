- The zone-tool entry builds its dependencies without changing command output or status — tests/program/test_entry_points.py::test_entry_point
- A detached fallback can import the package and write its record — tests/program/test_child_entries.py::test_detached_zone_fallback
- Review recording works through the hook's package imports — tests/runtime/integration/test_zone_guard_review_record.py::test_review_record
- Owned globs restrict the test paths passed to the child — tests/zone/integration/test_zone_cli.py::test_owned_globs
- The runner respects the configured launch path — tests/zone/unit/test_zone_tool_start_runner.py::test_start_runner_launch_path
- Submission preserves the normalized key, scope and command — tests/zone/integration/test_make_arguments.py::test_submit_keeps_key_scope_and_command
- Nested make retains the record identity — tests/zone/validation/test_make_records.py::test_record_identity
- A make job reports its queue outcome — tests/zone/validation/test_make_job.py::test_job_outcome
- A Jin check widens the requested paths — tests/zone/unit/test_ccjin_widen_call.py::test_ccjin_widen_call
- Claude settings keep their script names, arguments, output and exit codes — tests/program/test_entry_points.py::test_entry_point
- The review entry loads the checkout’s zone recorder — tests/program/test_service_entries.py::test_review_record_loads_zone_tool
- A warm run records its lock — zone/tests/test_warm_lock_record.py::test_warm_lock_record
- The push gate uses Homebrew Python and preserves the decision and audit on import failure — tests/program/test_hook_entries.py::test_push_entry
- The worktree entries create and remove a clean marked checkout with a private tool path — tests/program/test_hook_entries.py::test_worktree_entries
- Metrics prints the status and appends the event with a private tool path — tests/program/test_hook_entries.py::test_metrics_entry

## Team memory

- `team_memory` selects a backend from the manifest, the saved team choice or the plugin record, in that order. A first automatic choice is created under `ledger/memory-backend.lock` and remains fixed when the plugin is installed or removed. An explicit key does not create or replace the choice file — zone/tests/integration/test_dan_team_memory_pick.py
- The picker returns `TeamMemoryFiles` for `files` and `MootTeamMemory` over `TeamMemoryFiles` for `moot`; it alone names the choice, lock and plugin record paths. An unreadable plugin record counts as absent; an invalid saved choice raises `TeamMemoryError` and is not replaced.
- `central_memory` accepts only a MOOT backend, refuses a `folder` key and requires a nonempty team name with no whitespace — tests/unit/test_dan_central_memory.py
- Memory verbs use `verb_access` through `memory_check`. It resolves `CODETEAM_SESSION` and reads `[memory.policy]` through `memory_policy` using the supplied `machine_toml`. It returns `None` when allowed, otherwise the refusing rule's text. No seat, a missing or unreadable policy, and an unknown action each refuse and name the cause — tests/unit/test_dan_program_verb_access.py
- When `[memory.policy]` cannot be loaded, `verb_access` still allows the caller seat's own handoff (scope `repo`, kind `handoff`, read or read-write, target `None` or the caller's seat, no agent) once the seat has an agent in the manifest and passes the team check; every other call returns the policy fault unchanged, and with a policy loaded nothing changes — tests/unit/test_dan_program_verb_access.py
- `handoff_readable(manifest, seat, *, environ, machine_toml, manifest_path, files=None)` (dan.program.handoff_readable) answers the seat's own handoff read through `verb_access`: `None` when readable, otherwise the refusal; `seat` overrides CODETEAM_SESSION and CODETEAM_TEAM is read from `environ` — tests/unit/test_dan_program_handoff_readable.py
- `verb_access` takes kw-only `target` (the seat whose record is read; `None` is the caller) and `agent` (the subagent acting for the seat), and passes both to `seat_memory_access` without re-applying §10.8.2. A target that is not a seat of the manifest is refused, naming the target and the manifest file. A caller seat with no role is refused, naming the manifest file (`manifest_path`, required kw-only) and the key looked for in `[[assistants]]`, `[[lanes]]` and `orc_agent`. A refusal for an agent names the agent — tests/unit/test_dan_program_verb_access.py

## Scheduler

- Disk sampling can recover at the next interval — v2/tests/test_disk_watch.py::test_disk_read_recovers_on_next_interval

## Session

- The API stall check uses the local bounded transcript reader — tests/runtime/integration/test_v55_run_sh_ct_cases.py::test_api_error_timestamp
- Kind selection separates named tests from unclassified tests — tests/unit/test_kinds_switch.py::KindsSwitchTests::test_named_and_unnamed_selection
- Push-up fails closed if the ownership reader is unavailable — tests/runtime/test_walls_refusals.py::test_missing_rules_refuse_push
- The landing entry binds its own checkout’s launch service — tests/program/test_land_service.py::test_imports_launchd_from_own_checkout
- Each landing command accepts the team and parsed arguments — tests/program/test_land_namespace.py::test_land_namespace

## Landing history

- Every history attribute read by a landing package or a J6 module resolves in a fresh land entry — tests/program/test_land_history.py::test_land_history_names
- All declared landing services are available at dispatch — tests/program/test_land_namespace.py::test_land_namespace
- Each landing invocation gets its own Jin proof and receipt clients — tests/program/test_land_namespace.py::test_land_namespace
- Group selection starts the checkout’s pytest entry and keeps the project import path — lib/dan/contracts/test_zone.py::test_kind_entry
- Queue and findings leave process, launchd, Git history and Jin clients unopened — tests/program/test_land_namespace.py::test_read_only_opens_no_process_services
- The session can read a landing manifest and ownership rules without a process or history client — tests/program/test_runtime_bindings.py::test_manifest_readers_need_no_process
- Only an admitted landing SSH command with an absent or forwarded socket asks launchd for the agent — tests/program/test_runtime_bindings.py::test_landing_ssh_agent
