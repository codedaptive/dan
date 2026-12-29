## clock

- Recurring work starts immediately and ends before the caller leaves its context — lib/dan/contracts/test_clock.py::test_periodic
- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/test_clock.py::test_session_ids
- Sleeping advances the in-memory wall and elapsed clocks together — lib/dan/contracts/test_clock.py::test_sleep

## Tool commands

- Preserve the working directory, arguments, nonzero status and both text streams — lib/dan/contracts/test_tool_command.py::test_tool_output
- Report a missing executable as an OS error — lib/dan/contracts/test_tool_command.py::test_missing_command
- Reject an undecodable stream — lib/dan/contracts/test_tool_command.py::test_bad_text

## Index snapshots

- The memory snapshot preserves the source image and produces a readable copy — lib/dan/contracts/test_index_backup.py::test_committed_snapshot
- Missing and corrupt sources raise an OS error — lib/dan/contracts/test_index_backup.py::test_unusable_source

## files

- Nanosecond timestamp updates preserve bytes and never follow the final link — lib/dan/contracts/test_files.py::test_set_times_ns
- Directory clones preserve source bytes and leave an existing destination alone — lib/dan/contracts/test_files.py::test_clone_tree
- Binary lines preserve CR and invalid UTF-8 and directory probes distinguish absent paths — lib/dan/contracts/test_files.py::test_text_and_bytes
- A truncating run lock opens before the nonblocking probe, including under contention — lib/dan/contracts/test_files.py::test_truncating_lock
- Normalized paths and streamed UTF-8 records retain physical line boundaries — lib/dan/contracts/test_files.py::test_resolve_and_stream_records
- Folder globs return paths including hidden names, while shell globs return strings and respect leading dots — lib/dan/contracts/test_files.py::test_glob_forms
- Build output directories can be inspected, moved whole and removed — lib/dan/contracts/test_files.py::test_output_tree
- Link metadata is available without following the target and locking a link excludes writers on its target — lib/dan/contracts/test_files.py::test_symlink_metadata
- Home expansion preserves shell spelling or normalizes strict paths — lib/dan/contracts/test_files.py::test_expanduser
- Writing a script retains its inode and sets permissions only when requested — lib/dan/contracts/test_files.py::test_script_write
- Writing a script through a symlink updates the target contents and mode without replacing the link or inode — lib/dan/contracts/test_files.py::test_script_through_link
- Hook file operations preserve links, glob roots, inode identity, locked appends and borrowed lock descriptors — lib/dan/contracts/test_files.py::test_hook_records
- Bytes and metadata survive appends — lib/dan/contracts/test_files.py::test_append_and_info
- A second read sees new manifest contents — lib/dan/contracts/test_files.py::test_manifest
- Names and held inodes have separate lifetimes — lib/dan/contracts/test_files.py::test_locked_record
- Contended bounded waits advance virtual time to expiry — lib/dan/contracts/test_files.py::test_lock_timeout
- A scheduled release wakes the waiter before expiry — lib/dan/contracts/test_files.py::test_timed_handoff
- Unbounded waits can be released by another thread — lib/dan/contracts/test_files.py::test_blocking_handoff
- Private scratch copies retain mode, mtime and contents and cannot discard unrelated folders — lib/dan/contracts/test_files.py::test_private_copy

## team

- Landing teams store work orders and log rows and deliver the requested notification arguments — tests/program/test_land_folders.py::test_landing_team_contract
- Managed seats use ledger inboxes and external assistants use team inboxes — lib/dan/contracts/test_team.py::test_session_inputs
- Launch flags and exports preserve manifest precedence, ordering and the v5.5 unset — lib/dan/contracts/test_team.py::test_launch_order
- Seat reads follow team.json changes and a landing-off team's launch unsets JJ_CONFIG — lib/dan/contracts/test_team.py::test_landing_off_and_live_lanes
- A missing team.json gives the initialization diagnostic — lib/dan/contracts/test_team.py::test_missing_team_json
- Model overrides select the context window and blank flags are omitted — lib/dan/contracts/test_team.py::test_model_override_and_empty_flags
- The seat source supplies all seats separately from managed staff, launch targets, transcripts and lane paths — lib/dan/contracts/test_team.py::test_session_inputs
- Team settings retain their opening limit, trust path and installer result — lib/dan/contracts/test_team.py::test_session_machine
- Rendering writes the orchestrator role under the team home — lib/dan/contracts/test_team.py::test_session_roles
- Each session warning is delivered once with its text intact — lib/dan/contracts/test_team.py::test_session_warning

## hook team

- A seeded session answers to its key or agent name exactly, or its display name in any case; an unknown name gives `None` — lib/dan/contracts/integration/test_hook_team.py::test_session

## patrol

- Lead lookup checks requests before work orders and the repository store — lib/dan/contracts/test_patrol.py::test_lead_tree_search_order
- Session evidence preserves lane state, waits, tree paths, holds, activity and branch audit groups — lib/dan/contracts/test_patrol.py::test_lane_evidence
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript
- Occupancy includes descendants and refreshes at each round boundary — lib/dan/contracts/test_patrol.py::test_occupancy_is_sampled_once_each_round

## proc

- Watched jobs forward stdout and stderr independently — lib/dan/contracts/test_proc.py::test_watch_separates_streams
- Supervised jobs can append both streams to the job log — lib/dan/contracts/test_proc.py::test_supervised_log
- Supervised children run at the requested scheduling priority where permitted — lib/dan/contracts/test_proc.py::test_supervised_priority
- A descendant snapshot identifies children before their parent exits — lib/dan/contracts/integration/test_proc.py::test_descendants
- CPU samples are nonnegative when available and absent for a dead process — lib/dan/contracts/test_proc.py::test_signals
- Literal arguments, directory, environment, binary input, output routing and exit status survive a run — lib/dan/contracts/integration/test_proc.py::test_run[fake]
- A failed launch and an expired deadline raise distinguishable process errors — lib/dan/contracts/test_proc.py::test_failures[fake]
- Detached sessions return pids and append both streams to the requested log — lib/dan/contracts/test_proc.py::test_detached[fake]
- A supervised job exposes lines, a non-destructive timed wait and a final signed exit code — lib/dan/contracts/test_proc.py::test_supervised[fake]
- Individual and group signals end live jobs and invalid pids never target groups — lib/dan/contracts/test_proc.py::test_signals[fake]
- Tree termination stops a child and its parent when process enumeration is available — lib/dan/contracts/integration/test_proc.py::test_descendants[fake]
- When available, process birth has microsecond precision and guards against pid reuse — lib/dan/contracts/test_proc.py::test_signals
- FakeProc answers command, cwd, children and find from its configured processes — lib/dan/contracts/test_proc.py::test_command[fake], lib/dan/contracts/integration/test_proc.py::test_cwd[fake], lib/dan/contracts/integration/test_proc.py::test_children[fake], lib/dan/contracts/integration/test_proc.py::test_find[fake]
- FakeProc names only the platform's signals; start_job(new_group=) is recorded in Invocation.new_group — lib/dan/contracts/test_proc.py::test_missing_platform_signals, lib/dan/contracts/test_proc.py::test_start_job_group
- FakeKernel32 records each console control event and refuses an unknown group with error 87 — lib/dan/contracts/test_kernel32.py::test_generate_console_ctrl_event
- FakeProc records start_job(stdin_null=) in Invocation.stdin_null (default False, after new_group); a fake program's input is b"" either way — lib/dan/contracts/test_proc_stdin_null.py::test_start_job_stdin_null[fake]
- FakeProcQueries answers pgid, parent and cwds from its configured processes, and cwds raises on an empty list; FakeKernel32 takes snapshot_fails, and its strict_snapshot() then answers None — lib/dan/contracts/integration/test_proc.py::test_pgid[fake], lib/dan/contracts/integration/test_proc.py::test_parent[fake], lib/dan/contracts/integration/test_proc.py::test_cwds[fake], lib/dan/contracts/test_kernel32.py::test_strict_snapshot
- FakeProc has no separate zombie state: an exited fake process answers as a zombie does in the contract rows, pid_alive False, so cwd, pgid, parent and cwds treat it as gone — lib/dan/contracts/integration/test_proc.py::test_cwds, lib/dan/contracts/integration/test_proc.py::test_pgid, lib/dan/contracts/integration/test_proc.py::test_parent

## Herdr app

- FakeHerdrApp names only the spaces and tabs it was told about (know_space, know_tab), keeps the last name under the id, refuses any other id with HerdrAppUnknown, and answers available() as configured — lib/dan/contracts/integration/test_herdr_app.py
- FakeHerdrApp records each available/name_space/name_tab call in order in `calls`, refused calls included — tests/unit/test_dan_scheduler_herdr_app.py::test_fake_herdr_app_calls

## git

- The one-sided commit count and tip timestamp agree with the full history — lib/dan/contracts/test_git.py::test_history
- Hook Git queries preserve configuration overrides and tracked top-level names — lib/dan/contracts/test_git.py::test_hook_config_and_tracked_names
- Repository paths, object types, nested trees and raw blob bytes survive revision lookup — lib/dan/contracts/test_git.py::test_objects[fake]
- Branch checks and expected old ids protect ref creation, movement and deletion — lib/dan/contracts/test_git.py::test_ref_guards[fake]
- History preserves parent order, messages, dates, reachability, ranges and filters — lib/dan/contracts/test_git.py::test_history[fake]
- Search, raw changes and patches distinguish revisions without mutating the real index — lib/dan/contracts/test_git.py::test_diff[fake]
- Exact moves can be distinguished from separate additions and deletions — lib/dan/contracts/test_git.py::test_moves[fake]
- Private snapshots honor path exclusions without staging or moving HEAD — lib/dan/contracts/test_git.py::test_snapshot[fake]
- Unknown revisions fail without moving HEAD or registering a checkout — lib/dan/contracts/test_git.py::test_bad_revisions[fake]
- Merge previews combine independent edits to the same file — lib/dan/contracts/test_git.py::test_disjoint_edits[fake]
- The index, tracked changes, untracked names and working contents remain distinct — lib/dan/contracts/test_git.py::test_index[fake]
- Scoped cleanup removes ignored output only when requested and preserves tracked files — lib/dan/contracts/test_git.py::test_clean_generated_files[fake]
- Local settings, ignore rules, attributes and sparse paths follow repository state — lib/dan/contracts/test_git.py::test_settings[fake]
- Linked worktrees share refs, isolate files and protect dirty checkouts — lib/dan/contracts/test_git.py::test_worktrees[fake]
- Previewing a merge preserves HEAD and records both parents on a successful merge — lib/dan/contracts/test_git.py::test_merge[fake]
- A conflicting merge identifies paths, prevents tree writes and can be aborted — lib/dan/contracts/test_git.py::test_conflict[fake]
- Pick, revert, amend, reset and squash preserve their distinct index and history effects — lib/dan/contracts/test_git.py::test_replay[fake]
- A local validation clone can fetch, drop tracking refs and receive or delete check refs — lib/dan/contracts/test_git.py::test_check_clone[fake]
- FakeGit.tracks_top('.') answers whether the repository tracks any file — lib/dan/contracts/test_git.py::test_tracks_top_root

## Seat record

- FakeSeatRecord(runs) follows the SeatRecord contract by way of live_address_of — lib/dan/contracts/test_seat_record.py::test_live_address

## Memory check

- MemoryCheckTable grants by seat, seats, access and narrowing, checking the grant before the target, as verb_access does — lib/dan/contracts/test_memory_check.py::test_memory_check

## wuji

- Each Wuji instance keeps configuration and worktrees in memory — lib/dan/contracts/test_wuji.py::test_setup
- Temporary extra paths can be discarded without removing the request — lib/dan/contracts/test_wuji.py::test_folder
- Partner tips come from committed zone state — lib/dan/contracts/test_wuji.py::test_partners
- Conflicting versions of one file pause a join until resolved — lib/dan/contracts/test_wuji.py::test_conflict
- A folded request changes the patch under the same change ID — lib/dan/contracts/test_wuji.py::test_fold
- Landing consumes evidence for the selected commit and back-out restores the base — lib/dan/contracts/test_wuji.py::test_publication
- A concurrent origin change invalidates publication — lib/dan/contracts/test_wuji.py::test_origin_moved
- A zone replay conflict leaves completed moves intact and blocks squash until resolution — lib/dan/contracts/test_wuji.py::test_paused_zone

## ccjin

- An unrecorded project's prove exits 0 with no refusal or fault and runs its undeclared test, at zut and at rit — lib/dan/contracts/test_ccjin.py::test_unrecorded
- Jin evaluates covered files and keeps old commit answers separate from working inputs — lib/dan/contracts/test_ccjin.py::test_proof
- Failed checks retain their result until inputs change — lib/dan/contracts/test_ccjin.py::test_failed_check
- An ad hoc command evaluates its own inputs — lib/dan/contracts/test_ccjin.py::test_command_check
- Jin 2 reports work remaining, then reuses completed tests on the next batch — lib/dan/contracts/test_ccjin.py::test_batches
- Legacy prove refuses implicit selection without running checks — lib/dan/contracts/test_ccjin.py::test_legacy_selection_required

## panes

- A notification can be sent without waiting for the terminal process — lib/dan/contracts/test_panes.py::test_layout
- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/test_panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/test_panes.py::test_start_server
- A stopped session without a launcher reports server_start — lib/dan/contracts/test_panes.py::test_cannot_start
- A fake session owns its layout; FakePanes.seed_workspace (fake-only, not on the port) gives a test a workspace and its root pane — lib/dan/contracts/test_panes.py::test_layout
- An agent's keys and prompts affect its readable screen — lib/dan/contracts/test_panes.py::test_agent_input
- Missing agents refuse reads and input — lib/dan/contracts/test_panes.py::test_missing_agent
- Distinct windows receive lines by pane id — lib/dan/contracts/test_panes.py::test_tmux_windows

## mailstore

- A mailbox allocates ids and keeps the visible log separate from runtime messages — lib/dan/contracts/test_mailstore.py::test_queue_and_log
- Delivery uses the current state and accumulates flags — lib/dan/contracts/test_mailstore.py::test_mark_guard
- Held messages settle or return to their own queue — lib/dan/contracts/test_mailstore.py::test_hold_settle_release
- Delivered messages can be dropped only while awaiting a turn — lib/dan/contracts/test_mailstore.py::test_drop
- Read-only mailboxes reject new mail — lib/dan/contracts/test_mailstore.py::test_read_only

## launchd

- Queue launch requests target the installed job in the user domain — lib/dan/contracts/test_launchd.py::test_queue_kickstart
- Reinstall waits beyond 30 seconds for bootout and bootstrap — lib/dan/contracts/test_launchd.py::test_slow_reinstall
- A standalone unload that outlasts an explicit deadline returns false while the job is still visible — lib/dan/contracts/test_launchd.py::test_bootout_deadline
- Plist aliases and job labels are independent — lib/dan/contracts/test_launchd.py::test_retire_unloaded_copies
- Loaded and running jobs have separate lifetimes — lib/dan/contracts/test_launchd.py::test_job_lifecycle

## net

- HTTP requests record the method, URL, body and headers — lib/dan/contracts/test_net.py::test_moot_post_and_get
- Unconfigured routes behave as missing resources — lib/dan/contracts/test_net.py::test_http_error
- Simulated delays honor the requested timeout — lib/dan/contracts/test_net.py::test_timeout

## Zone command dependencies

- Directory links can be identified and resolved even with a missing child — lib/dan/contracts/test_files.py::test_directory_link
- FakeFiles.resolve raises FileError with errno ELOOP after 40 substitutions; the path it reports is the last one substituted, so callers check errno only — lib/dan/contracts/test_files.py::test_resolve_loop
- FakeFiles resolves link by link against a resolved prefix, up to 40 links, and raises the link-loop error (ELOOP) when strict — lib/dan/contracts/test_files_resolve.py::test_resolve_through_parent, lib/dan/contracts/test_files.py::test_resolve_loop
- A prefixed temporary directory stays under the requested parent — lib/dan/contracts/test_files.py::test_named_temporary_folder
- Piped output can be drained after exit — lib/dan/contracts/test_proc.py::test_drain_after_exit
- A background reader delivers each line — lib/dan/contracts/test_proc.py::test_background_output
- Leaving the interrupt scope restores SIGTERM behavior — lib/dan/contracts/test_proc.py::test_term_scope
- A snapshot works before the first commit — lib/dan/contracts/test_git.py::test_unborn_snapshot
- Receipt queries support JSON, displayed and direct commands — lib/dan/contracts/test_ccjin.py::test_legacy_answer
- The launcher can kickstart a loaded queue job — lib/dan/contracts/test_launchd.py::test_job_lifecycle
- Git reports paths touched since a request boundary, excluding partner histories — lib/dan/contracts/test_git.py::test_history
- Receipt counts distinguish an executed check from a reused answer — lib/dan/contracts/test_ccjin.py::test_receipt_counts
- An in-place write follows the existing file link and preserves the target inode — lib/dan/contracts/test_files.py::test_write_through_link
- Foreground and background readers split CR, LF and CRLF as text-mode lines — lib/dan/contracts/test_proc.py::test_stream_newlines
- The current herdr label waits through a pending bootout while the old label checks only once — lib/dan/contracts/test_launchd.py::test_bootout_already_pending

## Landing history

- Commit verification returns an empty result for unknown revisions and noncommit objects — lib/dan/contracts/test_git.py::test_verified_commit
- Git history reads preserve tree names, revision parents, squash refs, trailers and diffs — lib/dan/contracts/test_git.py::test_history_reads
- `FakeGit.commit_requests` (fakes/git_requests.py) understands `a..b`, `--not` and `^rev` — lib/dan/contracts/test_git.py::test_commit_requests
- A version-checked request starts at the reported zone base — lib/dan/contracts/test_wuji.py::test_prechecked_request
- Omitting a later request preserves the original patch and change ID — lib/dan/contracts/test_wuji.py::test_squash_without
- Initialization writes evidence rules and guard setup refuses foreign hooks — lib/dan/contracts/test_wuji.py::test_guard_setup

## Session effects

- Touch preserves existing bytes and a new symbolic link resolves to its target — lib/dan/contracts/test_files.py::test_touch_and_link
- Backup exclusions keep every refused path in input order, including duplicates — lib/dan/contracts/test_files.py::test_backup_exclusions
- Capturing a process returns decoded text for both streams while preserving launch errors — lib/dan/contracts/test_proc.py::test_capture
- Checked commands inherit streams and raise with the failed command and status — lib/dan/contracts/test_proc.py::test_checked_command
- Direct child paths include hidden entries — lib/dan/contracts/test_files.py::test_claim_and_remove

- The Jin 2 job runs one detached proof with the caller's log, environment and priority — lib/dan/contracts/test_ccjin.py::test_start_prove
- Jin 2 file queries return only current registered tests and their result IDs — lib/dan/contracts/test_ccjin.py::test_tests_for

## terminals

- FakeHcCore keeps one running flag per session; given a mapping from session to terminals that can be stopped and restarted (`StoppableTerminals`: `down()`, `restart()`; FakeTerminals is one), `stop(session)` brings that session's terminals down (open streams end, live terminals finish `lost`, every later call raises `core_unreachable`) and `ensure(session)` restarts a session it stopped, so the terminals answer again with no earlier terminal; a session never stopped keeps its terminals — lib/dan/tests/test_fake_hc_core.py
- The core must be generation 1 and version 0.1.23 or newer — lib/dan/contracts/test_terminals.py::test_version_floor
- The task is the final argument, and terminal labels survive lookup, filtering and changes to other labels — lib/dan/contracts/test_terminals.py::test_run_labels
- Status events identify the state and blocking kind, and leaving working advances the turn by one — lib/dan/contracts/test_terminals.py::test_status_events
- A blocked terminal refuses sends but accepts keys, and the screen shows the program’s supplied environment value — lib/dan/contracts/test_terminals.py::test_send_and_keys
- Waiting times out while working and returns done when work completes — lib/dan/contracts/test_terminals.py::test_wait
- Interrupting work returns stopped and the terminal reports idle — lib/dan/contracts/test_terminals.py::test_interrupt
- Normal exit reports the exit code, killing reports killed, and removal makes lookup fail with not_found — lib/dan/contracts/test_terminals.py::test_exit_kill_rm
- A kept terminal whose program dies by signal reports a lost event with reason signaled — lib/dan/contracts/test_terminals.py::test_lost
- `stop` ends every open event stream (ended; `take` returns what was queued, then nothing) and finishes every live terminal with reason `lost`, so `list` shows none and `list(finished=True)` shows each with state `finished` — tests/unit/test_dan_fake_terminals_stop.py::test_stop
- `down` does what `stop` does, then every call that reaches the core raises TerminalError `core_unreachable` until `restart`; `stop` alone sets no down state — lib/dan/contracts/integration/test_hc_core.py::test_hc_core_stop_ends_terminals
- `restart` stops the core (`stop`), then drops every terminal and screen, keeps the address counter, so no address is handed out twice, and clears the down state — lib/dan/contracts/test_terminals.py::test_address_not_reused
- `set_screen(terminal, text, machine=None)` replaces the terminal's whole screen with `text`, finding it as `get` does, so a later `read` returns exactly `text`; fake only, the real core has no such verb — tests/unit/test_dan_fake_terminals_state.py::test_set_screen
- `set_input(hook)` replaces the input hook given at construction: later `send`, `keys` and `interrupt` deliver `(address, text)` to `hook`, and `None` stops delivery while `send` still succeeds; fake only — tests/unit/test_dan_fake_terminals_state.py::test_set_input
- `list_all(labels=None, machine=None)` returns every terminal, live and finished, with the same label and machine filters as `list`; a terminal removed with `rm` is gone; fake only, kept for loop's `AllTerminals` — tests/unit/test_dan_fake_terminals_state.py::test_list
- `list(labels=None, machine=None, finished=False)` lists live terminals only; `finished=True` adds finished ones with state `finished`, with the same label and machine filters, as hc's `terminal.list` does with `all` — lib/dan/contracts/test_terminals.py::test_list_finished

## promotion

- `FakePolicy(fixtures)` (dan.fakes.promotion) looks each answer up in the shared fixture files and evaluates nothing — lib/dan/contracts/test_promotion.py::test_evaluate
- `promotion_cases(fixture)` gives cases for result and evaluate steps. A result case stores the result at its own revision, with no revisions map. For an evaluate step, the step's `policy` replaces the fixture's, its `results` follow the fixture's, and its `revision_of` gives the producer revisions — lib/dan/contracts/test_promotion.py::test_evaluate

## team memory

- `FakeTeamMemory(retire_failures=...)` returns those outcomes from `decide` and `set_milestone_status` — lib/dan/contracts/test_team_memory.py::test_fake_retire_outcomes
- With no `retire_failures`, both return `[]` — lib/dan/contracts/test_team_memory.py::test_decisions, lib/dan/contracts/test_team_memory.py::test_milestone_status
- `FakeCodexQueue(*, result=True)` (dan.fakes.codex_queue) records each attempted delivery and returns its configured result — lib/dan/contracts/test_codex_queue.py

## CLI probe

- `FakeAgy.probe` and `FakeGrok.probe` take the same timeout parameter and keep their configured availability — lib/dan/contracts/test_agy.py::test_agy_probe, lib/dan/contracts/test_grok.py::test_grok_probe
