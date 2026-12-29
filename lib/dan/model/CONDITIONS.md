- Manifest and JSON record types retain their dictionary representation — tests/unit/test_dan_model.py::test_record_shapes
- A session carries its seat identity and launch directory — tests/unit/test_dan_model.py::test_seat
- Each transcript scan owns its collections — tests/unit/test_dan_model.py::test_independent_scans
- Lock, squash and commit files retain distinct prefixes — tests/unit/test_dan_model.py::test_state_names
- Scheduler and patrol agree on ready states and start grace — tests/unit/test_dan_model.py::test_scheduler_values
- History results stay frozen and preserve optional result defaults — tests/unit/test_dan_model.py::test_history_results
- History errors retain the Wuji answer or the refused base positions — tests/unit/test_dan_model.py::test_history_refusal
- Session and guard errors carry their codes and refusal details — tests/unit/test_dan_model.py::test_session_errors
- The queue client reports the runner start failure — tests/buildq/runner/test_slot_start_runner.py::test_ensure_runner_raises_start_failure
- A stalled job write carries the affected ticket — tests/unit/test_dan_model.py::test_stalled_ticket
- A check that could not run has its own refusal type — tests/zone/unit/test_zone_tool_run_check.py::test_could_not_run_values
- Join, squash and trial merge results are immutable and compare by value — tests/unit/test_dan_model.py::test_result_dataclasses_are_frozen_and_equal
- Build queue settings default to six landing jobs — tests/unit/test_dan_model.py::test_queue_settings
- A successful launch job reinstall needs no reason and the result is immutable — zone/tests/test_launchd.py::test_result_is_frozen_and_success_reason_defaults_to_none
- A landing merge subject gives its change, zone and request, and any other subject gives none — tests/unit/test_dan_model_land_subject.py::test_land_subject

## clock

- Bounded durations reject negative sleep, nonfinite and out-of-range values — lib/dan/contracts/test_clock.py::test_invalid_sleep

## files

- File metadata exposes byte size and nanosecond and second times — lib/dan/contracts/test_files.py::test_append_and_info, lib/dan/contracts/test_files.py::test_file_info_wall_seconds
- Text conversion preserves binary records and distinguishes decoding policies — lib/dan/contracts/test_files.py::test_text_and_bytes
- Invalid byte offsets report EINVAL — lib/dan/contracts/test_files.py::test_byte_window
- Encoding a malformed record cannot replace a valid one — lib/dan/contracts/test_files.py::test_failed_write

## proc

- Exit fields distinguish codes, signals and an unknown result after adoption — tests/buildq/runner/test_buildq_job_exit.py::test_reconcile_job_exit
- Process exits retain raw streams and failures distinguish deadlines from start errors — lib/dan/contracts/integration/test_proc.py::test_run, lib/dan/contracts/test_proc.py::test_failures
- `platform_signals(*names)` gives the numbers of the named signals this platform has, skipping the names it lacks, and `kill_signal()` is SIGKILL, or SIGTERM where there is no SIGKILL (Windows) — tests/unit/test_dan_model_platform_signals.py::test_platform_signals

## git

- Git entries, commits, changes and linked checkouts retain their object identities — lib/dan/contracts/test_git.py::test_objects, lib/dan/contracts/test_git.py::test_history, lib/dan/contracts/test_git.py::test_diff, lib/dan/contracts/test_git.py::test_worktrees

## wuji

- Wuji refusals retain the parsed answer and its typed outcome — lib/dan/contracts/test_wuji.py::test_origin_moved
- The supported Wuji version excludes obsolete and unreadable releases — lib/dan/tests/test_wuji.py::test_version_floor

## ccjin

- A Jin proof contains per-test outcome, timing, reuse, dispute and result identity — lib/dan/contracts/test_ccjin.py::test_proof
- A broken Jin transport is distinct from a returned failing verdict — lib/dan/contracts/test_ccjin.py::test_transport_error

## panes

- A missing terminal target carries a tmux diagnostic — lib/dan/contracts/test_panes.py::test_tmux_windows

## mailstore

- Drop outcomes distinguish missing, delivered and already dropped messages — lib/dan/contracts/test_mailstore.py::test_drop
- Persisted mail flags combine across delivery attempts — lib/dan/contracts/test_mailstore.py::test_mark_guard

## launchd

- Job labels and programs identify old copies independent of filename — lib/dan/contracts/test_launchd.py::test_installed_plists
- Distinct UTF-8 session names retain distinct job labels — lib/dan/tests/test_jobs.py::test_server_labels
- A failed service installation reports the label and reason — tests/buildq/watchdog/test_watchdog_install.py::test_launchd_arguments_and_error
- `launchd_job(label, arguments, home, *, path_lead=(), path_tail=..., env=None, keys=None)` is the one launchd job builder: Label, ProgramArguments, ProcessType Interactive, and a PATH of path_lead, /opt/homebrew/bin, <home>/.local/bin and path_tail, plus env and keys, keeping each caller's plist bytes — tests/unit/test_dan_model_launchd_job.py::test_launchd_job, tests/unit/test_dan_adapters_panes.py::test_ensure_server_writes_launchd_plist
- `agent_label(manifest, kind)` gives a team's launchd agent label, com.codeteam.dan.<manifest stem>.<kind> — lib/dan/tests/test_agent_label.py::test_agent_label

## buildq

- The wait notice precedes cached answers at the configured interval — tests/zone/unit/test_single_wait.py::test_wait_for_lock_repeats_at_each_interval_until_taken

- Tool lookup reports a missing executable outside wrappers — tests/buildq/scenarios/integration/test_slot_queue.py::test_no_wrapper_recursion

## net

- A network error retains the HTTP status — lib/dan/contracts/test_net.py::test_http_error

## team

- `Team` carries an optional memory table.
- The seat key is the environment's `CODETEAM_SESSION`; an unset or empty value gives `None` — tests/unit/test_dan_model_session_key.py::test_session_key
- A session answers its key or agent name exactly, or its display name in any case — tests/unit/test_dan_model_session_answers.py::test_session_answers
- A session's `home` is kept when supplied — tests/unit/test_dan_model_session_home.py
- A session's `home` defaults to `None` — tests/unit/test_dan_model_session_home.py
- A team view supplies report settings and seat list IDs — v2/tests/test_list_reports.py::test_reports
- Launch configuration groups flags, settings, exports and paths — lib/dan/contracts/test_team.py::test_session_inputs
- `SeatData.seats` includes `orc` and every `[[assistants]]` name, externals included. `staff` stays `orc` plus managed assistants. Live launch targets are separate — lib/dan/contracts/test_team.py::test_session_inputs
- Team settings capture the opening machine values — lib/dan/contracts/test_team.py::test_session_machine
- Patrol instructions and wake tokens agree on which lead findings wake the orchestrator — v2/tests/test_patrol_text.py::test_patrol_text_finding_routing_tokens
- dan.model.patrol.TEXT is LEAD_IN + ROUTING; ROUTING is the routing text without the lead-in, for a sender that supplies its own — tests/unit/test_dan_model.py::test_patrol_text_parts
- ROUTING ends with every WAKES kind, listed by dan.model.wake_list in WAKES's order, then `Lines: `; a kind added to WAKES appears in ROUTING and TEXT with no other edit — tests/unit/test_dan_patrol_wake_list.py::test_patrol_text_wakes, tests/unit/test_dan_patrol_wake_list.py::test_wake_list
- Waiting stages apply equally to landing and nonlanding teams — v2/tests/test_lane_lines.py::test_lane_lines_skips_nonlanding_waits
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript

## Handoffs

- `handoff_path(ledger, seat)` returns `<ledger>/handoffs/<seat>.md` without I/O and raises `TeamMemoryError` for `''`, `.`, `..` or any seat containing `/`. `OLD_HANDOFF_PATH` in the same module names `ledger/reports/handoff.md` — tests/unit/test_dan_model_handoff_path.py

## Model routing

- `plugin_install_path(record_text, plugin)` takes the caller's `installed_plugins.json` text, matches the name before `@` and returns the first non-empty string `installPath` as written. Missing or malformed text, a missing plugin or no usable path gives `None` — tests/unit/test_dan_model_plugin_install_path.py
- `model_family(model)` is the one lookup from a model string to its family name or `None`. `ModelRefused` is a `ValueError` carrying `model`, `source` and `harnesses`. The source is `primary` or `fallback` for routing, the flag or environment name for launch validation, or the settings key as written for settings validation. The harnesses are those the family allows regardless of team routing, empty when no family matches — tests/unit/test_dan_model_route.py, tests/unit/test_dan_model_validate_launch.py, tests/unit/test_dan_model_validate_settings.py
- `check_launch(seat, argv, env, settings, *, routing=None, role=None, settings_files=(), harness="claude", parent=None, grok_models=())` checks the launch against the selected harness and model routing. `parent` is the parent seat's harness name, not its seat or session identifier. A Claude child of a Codex seat must use `-p` or `--print` and an allowed Claude model; a Claude model launched in the Codex harness is refused, naming the model, its source and the allowed harnesses. The caller supplies each file as a path paired with its parsed value or the caught `OSError` or `ValueError`; `dan.model` reads no files. When more than one source sets a model, the line's model flags are named before the env keys, and the env keys before the inline --settings values. An empty or blank model value in an env key or a settings key sets no model and is skipped. — tests/unit/test_dan_model_check_launch.py
- `check_launch` raises `ModelRefused` with `refused model` and the allowed harnesses or `no family matches the model` for a refused model. Other refusals read `refused <source>: <reason>`, naming the flag, environment key, `--settings (key)` or `path (key)`. A second `--model` gives `refused --model (second): one explicit model required` or, if bare, `refused --model (second): missing model`. An empty or blank argv model value is no value, refused as `refused <flag>: missing model` (or `<flag> (second)` for a second model flag). — tests/unit/test_dan_model_check_launch.py

## Seat record

- A seat run carries address, seat, started_at, previous_address (None for a first run), reason, parent (empty for a seat), ended_at (None while live) and exit_code — lib/dan/contracts/test_seat_record.py::test_live_address
- live_address_of(runs) answers the last run's address while it has no ended_at, else None — tests/unit/test_dan_model_live_address_of.py::test_live_address_of

## Scheduler

- Label prefixes enumerate current and legacy runner families — tests/unit/test_codeteam_runner_jobs.py::test_launchd_label_constants

## terminals

- team_session(product) is "dan-<product>" — lib/dan/tests/test_team_session.py
- The core must be generation 1 and version 0.1.23 or newer — lib/dan/contracts/test_terminals.py::test_version_floor
- The task is the final argument, and terminal labels survive lookup, filtering and changes to other labels — lib/dan/contracts/test_terminals.py::test_run_labels
- Status events identify the state and blocking kind, and leaving working advances the turn by one — lib/dan/contracts/test_terminals.py::test_status_events
- A blocked terminal refuses sends but accepts keys, and the screen shows the program’s supplied environment value — lib/dan/contracts/test_terminals.py::test_send_and_keys
- Waiting times out while working and returns done when work completes — lib/dan/contracts/test_terminals.py::test_wait
- Interrupting work returns stopped and the terminal reports idle — lib/dan/contracts/test_terminals.py::test_interrupt
- Normal exit reports the exit code, killing reports killed, and removal makes lookup fail with not_found — lib/dan/contracts/test_terminals.py::test_exit_kill_rm
- A kept terminal whose program dies by signal reports a lost event with reason signaled — lib/dan/contracts/test_terminals.py::test_lost
- `is_backporter(key, row)` is true when the row's role, or the key when the row has no role, is `backporter` in any case — lib/dan/tests/test_is_backporter.py::test_is_backporter

## promotion

- `Evaluation.from_answer` reads `eligible`, the requirement names and the `missing`, `failed`, `held` and `stale` lists; an `eligible` that is absent or not a bool raises `PolicyFault("unreadable-json")` — tests/unit/test_dan_model_promotion.py::test_from_answer
- `Evaluation.reasons` holds each requirement's `alternatives` unchanged — tests/unit/test_dan_adapters_ccwko.py::test_evaluate_answer
- `PolicyResult.to_json()` gives the result's fields, `evidence` as a list, with `supersedes` only when set — tests/unit/test_dan_model_policy_result.py::test_to_json
- `PolicyFault(outcome, detail)` carries the outcome a caller branches on — tests/unit/test_dan_adapters_ccwko.py::test_evaluate_fault

## team memory

- `RetireOutcome(state, fact_id, reason)` is plain data; `state` is one of `settled`, `still active`, `unknown` — lib/dan/contracts/test_team_memory.py::test_fake_retire_outcomes
- `validate_launch("codex", argv, env, snapshot=path)` accepts `-p <path>` only as a separate argument naming the checked snapshot the caller passes; every other `-p`, `-c`, `--config`, `--profile`, `--oss` and `--local-provider` stays refused (herdr-core §17.2) — tests/unit/test_dan_model_validate_launch.py
- `CODEX_OVERRIDES` (dan.model.codex_overrides) is the one list of Codex configuration overrides refused by both launch checks, including `--oss=` — tests/unit/test_dan_model_validate_launch.py, tests/unit/test_dan_manifest_codex_launch.py
- `CodexLaunchRefused` (dan.model.codex_launch_refused) is a `ValueError` carrying the seat, reason and detail of a refused Codex start; nothing falls back to Claude — tests/unit/test_dan_manifest_codex_launch.py
- `manifest_team_name(manifest, path)` (dan.model.manifest_team_name) returns the manifest's non-empty string `product`, else the stem of the path the caller resolved; it reads no file — tests/unit/test_dan_model_manifest_team_name.py
