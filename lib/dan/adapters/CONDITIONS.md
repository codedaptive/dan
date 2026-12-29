## clock

- Recurring work starts immediately and ends before the caller leaves its context — lib/dan/contracts/test_clock.py::test_periodic
- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/test_clock.py::test_session_ids
- Wall time and integer nanoseconds share the Unix epoch — lib/dan/contracts/test_clock.py::test_wall_units
- Sleeping advances monotonic elapsed time — lib/dan/contracts/test_clock.py::test_sleep

## Tool commands

- Preserve the working directory, arguments, nonzero status and both text streams — lib/dan/contracts/test_tool_command.py::test_tool_output
- Report a missing executable as an OS error — lib/dan/contracts/test_tool_command.py::test_missing_command
- Reject an undecodable stream — lib/dan/contracts/test_tool_command.py::test_bad_text

## Index snapshots

- A read-only SQLite snapshot includes committed WAL pages — lib/dan/contracts/test_index_backup.py::test_committed_snapshot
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
- Whole records publish by sibling replacement and preserve requested permissions — lib/dan/contracts/test_files.py::test_atomic_publication
- Failed writes clean up staging files — lib/dan/contracts/test_files.py::test_failed_write
- Append keeps the inode and updates byte counts — lib/dan/contracts/test_files.py::test_append_and_info
- Manifest failures keep their original diagnostics — lib/dan/contracts/test_files.py::test_manifest_errors
- Lock probes never truncate the record — lib/dan/contracts/test_files.py::test_lock_probe
- Blocking exclusive lock waits for release — lib/dan/contracts/test_files.py::test_blocking_handoff
- Bounded exclusive lock supports retries after expiry — lib/dan/contracts/test_files.py::test_lock_timeout
- A lock granted within the bound is handed to the writer — lib/dan/contracts/test_files.py::test_timed_handoff
- Private scratch copies retain mode, mtime and contents and cannot discard unrelated folders — lib/dan/contracts/test_files.py::test_private_copy
- `LocalFiles` imports without fcntl and chooses msvcrt — tests/unit/test_dan_files_lock.py::test_windows_lock
- The msvcrt lock is exclusive, waits without a bound and expires with one — tests/unit/test_dan_files_lock.py::test_windows_lock
- The msvcrt unlock releases the region that was locked — tests/unit/test_dan_files_lock.py::test_windows_unlock
- A locked append waits for the holder and releases its lock — tests/unit/test_dan_files_lock.py::test_windows_append
- A locked record can be rewritten where `os.pwrite` does not exist — tests/unit/test_dan_files_lock.py::test_write_locked_without_pwrite
- LocalFiles.lock(follow=False) refuses a final symlink or reparse point (junction) with ELOOP on every OS. On Windows it creates the lock file with CreateFileW(CREATE_NEW, FILE_FLAG_OPEN_REPARSE_POINT) and opens an existing one with CreateFileW(OPEN_EXISTING, FILE_FLAG_OPEN_REPARSE_POINT), read-only for a create=False probe. So a link swapped in after the lstat, on a new or an existing lock file, is never followed: its target is never created or opened, and the swap is refused with ELOOP (EACCES for a swapped-in directory link). On POSIX a link swapped in during the create is refused and what it made is left in place — tests/unit/test_dan_files_lock.py::test_windows_create_never_follows, tests/unit/test_dan_files_lock.py::test_lock_refuses_symlink_on_create

## team

- Managed seats use ledger inboxes and external assistants use team inboxes — lib/dan/contracts/test_team.py::test_session_inputs
- Launch flags and exports preserve manifest precedence, ordering and the v5.5 unset — lib/dan/contracts/test_team.py::test_launch_order
- Seat reads follow team.json changes and a landing-off team's launch unsets JJ_CONFIG — lib/dan/contracts/test_team.py::test_landing_off_and_live_lanes
- A missing team.json gives the initialization diagnostic — lib/dan/contracts/test_team.py::test_missing_team_json
- Model overrides select the context window and blank flags are omitted — lib/dan/contracts/test_team.py::test_model_override_and_empty_flags
- The seat source supplies all seats separately from managed staff, launch targets, transcripts and lane paths — lib/dan/contracts/test_team.py::test_session_inputs
- Team settings retain their opening limit, trust path and installer result — lib/dan/contracts/test_team.py::test_session_machine
- Rendering writes the orchestrator role under the team home — lib/dan/contracts/test_team.py::test_session_roles
- Each session warning is delivered once with its text intact — lib/dan/contracts/test_team.py::test_session_warning

## patrol

- Lead lookup checks requests before work orders and the repository store — lib/dan/contracts/test_patrol.py::test_lead_tree_search_order
- Session evidence preserves lane state, waits, tree paths, holds, activity and branch audit groups — lib/dan/contracts/test_patrol.py::test_lane_evidence
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript
- Occupancy includes descendants and refreshes at each round boundary — lib/dan/contracts/test_patrol.py::test_occupancy_is_sampled_once_each_round

## proc

- macOS birth tokens match the full libproc value for this process and a child — lib/dan/contracts/test_proc.py::test_birth_matches_libproc
- On Linux, birth is the start ticks in /proc/<pid>/stat over SC_CLK_TCK plus /proc/stat btime, precise to one clock tick; a zombie is not alive but may still have a birth token, and a gone pid gives None — lib/dan/contracts/test_proc.py::test_birth_matches_procfs
- Watched jobs forward stdout and stderr independently — lib/dan/contracts/test_proc.py::test_watch_separates_streams
- Supervised jobs can append both streams to the job log — lib/dan/contracts/test_proc.py::test_supervised_log
- Supervised children run at the requested scheduling priority where permitted — lib/dan/contracts/test_proc.py::test_supervised_priority
- A descendant snapshot identifies children before their parent exits — lib/dan/contracts/integration/test_proc.py::test_descendants
- CPU samples are nonnegative when available and absent for a dead process — lib/dan/contracts/test_proc.py::test_signals
- Literal arguments, directory, environment, binary input, output routing and exit status survive a run — lib/dan/contracts/integration/test_proc.py::test_run[adapter]
- A failed launch and an expired deadline raise distinguishable process errors — lib/dan/contracts/test_proc.py::test_failures[adapter]
- Detached sessions return pids and append both streams to the requested log — lib/dan/contracts/test_proc.py::test_detached[adapter]
- A supervised job exposes lines, a non-destructive timed wait and a final signed exit code — lib/dan/contracts/test_proc.py::test_supervised[adapter]
- Individual and group signals end live jobs and invalid pids never target groups — lib/dan/contracts/test_proc.py::test_signals[adapter]
- Tree termination stops a child and its parent when process enumeration is available — lib/dan/contracts/integration/test_proc.py::test_descendants[adapter]
- When available, process birth has microsecond precision and guards against pid reuse — lib/dan/contracts/test_proc.py::test_signals
- On Windows, pid_alive asks the process's exit code (STILL_ACTIVE); birth comes from the process creation time; group signal and kill_tree end the tree children first — tests/unit/test_dan_adapters_proc_windows.py
- start_job(new_group=True) starts the job as the leader of its own process group (POSIX process_group=0, Windows CREATE_NEW_PROCESS_GROUP) — lib/dan/contracts/test_proc.py::test_start_job_group
- On Windows, SIGINT or SIGBREAK sent to a job started with new_group=True sends CTRL_BREAK_EVENT to its group through Kernel32.generate_console_ctrl_event and terminates nothing; other signals terminate as before — lib/dan/contracts/test_proc.py::test_windows_signal_started_group
- start_job gives the child `subprocess.DEVNULL` as input when `log` or `stdin_null` is set and otherwise inherits, on POSIX and Windows alike — lib/dan/contracts/test_proc_stdin_null.py::test_start_job_stdin_null[adapter], tests/unit/test_dan_adapters_proc_start_job.py
- POSIX pgid comes from os.getpgid; parent and cwds come from ps and lsof, each call with a 30 s deadline; Windows refuses pgid and answers parent and cwds from `Kernel32.strict_snapshot` — lib/dan/contracts/integration/test_proc.py::test_pgid[adapter], lib/dan/contracts/integration/test_proc.py::test_parent[adapter], lib/dan/contracts/integration/test_proc.py::test_cwds[adapter], tests/unit/test_dan_adapters_proc_windows.py

## git

- Patrol asks Git for a one-sided count and just the tip timestamp — lib/dan/contracts/test_git.py::test_patrol_history_reads
- The one-sided commit count and tip timestamp agree with the full history — lib/dan/contracts/test_git.py::test_history
- Hook Git queries preserve configuration overrides and tracked top-level names — lib/dan/contracts/test_git.py::test_hook_config_and_tracked_names
- Repository paths, object types, nested trees and raw blob bytes survive revision lookup — lib/dan/contracts/test_git.py::test_objects[adapter]
- Branch checks and expected old ids protect ref creation, movement and deletion — lib/dan/contracts/test_git.py::test_ref_guards[adapter]
- History preserves parent order, messages, dates, reachability, ranges and filters — lib/dan/contracts/test_git.py::test_history[adapter]
- Search, raw changes and patches distinguish revisions without mutating the real index — lib/dan/contracts/test_git.py::test_diff[adapter]
- Exact moves can be distinguished from separate additions and deletions — lib/dan/contracts/test_git.py::test_moves[adapter]
- Private snapshots honor path exclusions without staging or moving HEAD — lib/dan/contracts/test_git.py::test_snapshot[adapter]
- Unknown revisions fail without moving HEAD or registering a checkout — lib/dan/contracts/test_git.py::test_bad_revisions[adapter]
- Merge previews combine independent edits to the same file — lib/dan/contracts/test_git.py::test_disjoint_edits[adapter]
- The index, tracked changes, untracked names and working contents remain distinct — lib/dan/contracts/test_git.py::test_index[adapter]
- Scoped cleanup removes ignored output only when requested and preserves tracked files — lib/dan/contracts/test_git.py::test_clean_generated_files[adapter]
- Local settings, ignore rules, attributes and sparse paths follow repository state — lib/dan/contracts/test_git.py::test_settings[adapter]
- Linked worktrees share refs, isolate files and protect dirty checkouts — lib/dan/contracts/test_git.py::test_worktrees[adapter]
- Previewing a merge preserves HEAD and records both parents on a successful merge — lib/dan/contracts/test_git.py::test_merge[adapter]
- A conflicting merge identifies paths, prevents tree writes and can be aborted — lib/dan/contracts/test_git.py::test_conflict[adapter]
- Pick, revert, amend, reset and squash preserve their distinct index and history effects — lib/dan/contracts/test_git.py::test_replay[adapter]
- A local validation clone can fetch, drop tracking refs and receive or delete check refs — lib/dan/contracts/test_git.py::test_check_clone[adapter]
- A history git call whose folder is missing or not a directory (FileNotFoundError, or NotADirectoryError such as Windows WinError 267) raises GitError 'no folder at <repo>' — lib/dan/contracts/test_no_folder.py::test_git_resolve_reports_no_folder

## wuji

- Wuji checks its release before setup and creation, and installs Dan's guard — lib/dan/contracts/test_wuji.py::test_setup
- A missing tool or unusable JSON raises JjError without a refusal answer — lib/dan/contracts/test_wuji.py::test_transport_error
- A ccwuji call whose cwd is missing, or raises NotADirectoryError where the cwd is not a directory, raises JjError 'no folder at <cwd>' — lib/dan/contracts/test_no_folder.py::test_wuji_command_reports_no_folder_for_file
- Only a zero-byte request index lock with no holder is removed before saving — lib/dan/contracts/test_wuji.py::test_stale_index
- Nonblocking after-publish returns a held lock to the caller — lib/dan/contracts/test_wuji.py::test_busy
- Request verbs omit the team actor and land evidence identifies codeteam-land — lib/dan/contracts/test_wuji.py::test_publication
- A moved origin retains the exit, found position and integration position — lib/dan/contracts/test_wuji.py::test_origin_moved

## ccjin

- Jin 2 returns proof IDs, distinguishes new work from reuse and queries exact commits — lib/dan/contracts/test_ccjin.py::test_proof
- Jin startup or malformed output raises JinError — lib/dan/contracts/test_ccjin.py::test_transport_error
- Legacy discovery, selectors and receipt detail retain their native answers — lib/dan/contracts/test_ccjin.py::test_receipts
- Ad hoc checks receive their own arguments after the JSON option — lib/dan/contracts/test_ccjin.py::test_command_check
- Jin 2 does not refuse an unrecorded project: it proves its undeclared tests and exits 0 when they pass — lib/dan/contracts/test_ccjin.py::test_unrecorded
- Jin 2 reports work remaining, then reuses completed tests on the next batch — lib/dan/contracts/test_ccjin.py::test_batches
- Legacy prove refuses implicit selection without running checks — lib/dan/contracts/test_ccjin.py::test_legacy_selection_required

## panes

- Missing pane and process fields raise KeyError — lib/dan/contracts/test_panes.py::test_malformed_identity
- Herdr commands inherit stdin and use the current environment for each call — lib/dan/contracts/test_panes.py::test_herdr_environment_and_input
- Herdr rejects invalid UTF-8 in either output stream — lib/dan/contracts/test_panes.py::test_herdr_strict_decoding
- A notification can be sent without waiting for the terminal process — lib/dan/contracts/test_panes.py::test_layout
- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/test_panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/test_panes.py::test_start_server
- A stopped session without a launcher reports server_start — lib/dan/contracts/test_panes.py::test_cannot_start
- A stopped herdr tolerates best-effort notifications and reports failed mutations — lib/dan/contracts/test_panes.py::test_offline
- Herdr pane changes stamp last_action and display updates leave it alone — lib/dan/contracts/test_panes.py::test_layout
- A missing agent raises HerdrError and cannot be prompted — lib/dan/contracts/test_panes.py::test_missing_agent
- Process identity and the visible and recent reads refer to the addressed agent — lib/dan/contracts/test_panes.py::test_agent_input
- A fresh tmux session and subsequent window accept literal lines and Enter — lib/dan/contracts/test_panes.py::test_tmux_windows

## mailstore

- SQLite preserves message fields and logs team mail once — lib/dan/contracts/test_mailstore.py::test_queue_and_log
- Old databases gain ride and flags, with no-wake on queued broadcasts — lib/dan/contracts/test_mailstore.py::test_migrate_broadcast
- A guarded update preserves attempts, timestamps and ORed flags — lib/dan/contracts/test_mailstore.py::test_mark_guard
- Settling counts no new attempt and release preserves held mail for other targets — lib/dan/contracts/test_mailstore.py::test_hold_settle_release
- A drop cannot overwrite a completed delivery — lib/dan/contracts/test_mailstore.py::test_drop
- Recent mail folds Unicode senders and matches exact targets — lib/dan/contracts/test_mailstore.py::test_history
- Invalid flag values raise MailError before insertion — lib/dan/contracts/test_mailstore.py::test_invalid_flags
- Read-only inspection sees committed mail and rejects writes — lib/dan/contracts/test_mailstore.py::test_read_only
- Delivery windows include older waiting rows and exclude runtime commands — lib/dan/contracts/test_mailstore.py::test_deck_and_status

## launchd

- The current herdr label waits through a pending bootout while the old label checks only once — lib/dan/contracts/test_launchd.py::test_bootout_already_pending
- Queue launch requests target the installed job in the user domain — lib/dan/contracts/test_launchd.py::test_queue_kickstart
- Reinstall waits beyond 30 seconds for bootout and bootstrap — lib/dan/contracts/test_launchd.py::test_slow_reinstall
- A standalone unload that outlasts an explicit deadline returns false while the job is still visible — lib/dan/contracts/test_launchd.py::test_bootout_deadline
- Plists are matched by label and program in filename order — lib/dan/contracts/test_launchd.py::test_installed_plists
- A loaded job can be started, restarted, reinstalled and unloaded — lib/dan/contracts/test_launchd.py::test_job_lifecycle
- A reinstall retires the previous label first — lib/dan/contracts/test_launchd.py::test_retire_on_reinstall
- Retirement leaves unrelated plists alone — lib/dan/contracts/test_launchd.py::test_retire_unloaded_copies
- Missing jobs can be unloaded and fail to start — lib/dan/contracts/test_launchd.py::test_absent_job
- Listing returns sorted labels or a LaunchdError — lib/dan/contracts/test_launchd.py::test_job_list
- `Launchctl` reads the caller's uid when it first addresses the GUI domain, not when it is built; off macOS the CPU reader answers unknown without loading libproc — tests/unit/test_dan_adapters_launchd.py, tests/unit/test_dan_adapters_cpu.py

## net

- POST and GET preserve bytes and user-supplied headers — lib/dan/contracts/test_net.py::test_moot_post_and_get
- HTTP failures retain status — lib/dan/contracts/test_net.py::test_http_error
- Socket timeouts produce NetworkError without an HTTP status — lib/dan/contracts/test_net.py::test_timeout
- Malformed and non-HTTP URLs raise NetworkError — lib/dan/contracts/test_net.py::test_invalid_url

## Zone command dependencies

- Directory links can be identified and resolved even with a missing child — lib/dan/contracts/test_files.py::test_directory_link
- LocalFiles.resolve raises FileError with errno ELOOP on a symlink loop; a missing or dangling path still returns its resolved path without error — lib/dan/contracts/test_files.py::test_resolve_loop
- A prefixed temporary directory stays under the requested parent — lib/dan/contracts/test_files.py::test_named_temporary_folder
- Piped output can be drained after exit — lib/dan/contracts/test_proc.py::test_drain_after_exit
- A background reader delivers each line — lib/dan/contracts/test_proc.py::test_background_output
- Leaving the interrupt scope restores SIGTERM behavior — lib/dan/contracts/test_proc.py::test_term_scope
- A snapshot works before the first commit — lib/dan/contracts/test_git.py::test_unborn_snapshot
- Receipt queries support JSON, displayed and direct commands — lib/dan/contracts/test_ccjin.py::test_legacy_answer
- The launcher can kickstart a loaded queue job — lib/dan/contracts/test_launchd.py::test_job_lifecycle
- Runner startup selects the GUI domain and isolates its session — lib/dan/contracts/test_launchd.py::test_runner_command
- The loop uses HttpNet for JSON-RPC with its five-second socket timeout — v2/tests/test_idle_mode.py::test_idle_clear
- Git reports paths touched since a request boundary, excluding partner histories — lib/dan/contracts/test_git.py::test_history
- Receipt counts distinguish an executed check from a reused answer — lib/dan/contracts/test_ccjin.py::test_receipt_counts
- An in-place write follows the existing file link and preserves the target inode — lib/dan/contracts/test_files.py::test_write_through_link
- Foreground and background readers split CR, LF and CRLF as text-mode lines — lib/dan/contracts/test_proc.py::test_stream_newlines
- A blocking Wuji retry names the holder once, while a nonblocking refusal stays quiet — lib/dan/contracts/test_wuji.py::test_lock_notice
- The hang rule accounts for CPU consumed by the process tree — zone/tests/test_hang_rule.py::test_tree_cpu

## Landing history

- Commit verification returns an empty result for unknown revisions and noncommit objects — lib/dan/contracts/test_git.py::test_verified_commit
- Git history reads preserve tree names, revision parents, squash refs, trailers and diffs — lib/dan/contracts/test_git.py::test_history_reads
- A version-checked request starts at the reported zone base — lib/dan/contracts/test_wuji.py::test_prechecked_request
- Omitting a later request preserves the original patch and change ID — lib/dan/contracts/test_wuji.py::test_squash_without
- Initialization writes evidence rules and guard setup refuses foreign hooks — lib/dan/contracts/test_wuji.py::test_guard_setup
- History reports an inconclusive holder check and keeps the request lock — zone/tests/test_codeteam_stale_index_lock.py::test_remove_stale_index_lock

## Session effects

- Touch preserves existing bytes and a new symbolic link resolves to its target — lib/dan/contracts/test_files.py::test_touch_and_link
- Backup exclusions keep every refused path in input order, including duplicates — lib/dan/contracts/test_files.py::test_backup_exclusions
- Capturing a process returns decoded text for both streams while preserving launch errors — lib/dan/contracts/test_proc.py::test_capture
- Checked commands inherit streams and raise with the failed command and status — lib/dan/contracts/test_proc.py::test_checked_command
- Direct child paths include hidden entries — lib/dan/contracts/test_files.py::test_claim_and_remove

- The Jin 2 job runs one detached proof with the caller's log, environment and priority — lib/dan/contracts/test_ccjin.py::test_start_prove
- Jin 2 file queries return only current registered tests and their result IDs — lib/dan/contracts/test_ccjin.py::test_tests_for

## terminals

- SocketTerminals.for_session(session, environ) finds that session's hc socket in hc's own order and opens a working core; an empty session gives none — lib/dan/contracts/integration/test_terminals.py::test_open_terminals
- hc_socket_path takes the session from its caller; an empty session gives none, and HC_SESSION in the environment is not read — lib/dan/tests/test_hc_socket_path.py
- HcServer(binary, environ, seat_env) starts and stops a real core using a clean environment: nonempty HOME, USER, LOGNAME, LANG, TMPDIR, PATH and CODETEAM_CLAUDE_BIN from environ, then seat_env, then HC_SESSION set to the named session, then nonempty XDG_RUNTIME_DIR, XDG_STATE_HOME and HC_SOCKET from environ. The final session and routing values override seat_env — lib/dan/tests/test_core_env.py; lib/dan/contracts/integration/test_hc_core.py

- The core must be generation 1 and version 0.1.23 or newer — lib/dan/contracts/test_terminals.py::test_version_floor
- The task is the final argument, and terminal labels survive lookup, filtering and changes to other labels — lib/dan/contracts/test_terminals.py::test_run_labels
- Status events identify the state and blocking kind, and leaving working advances the turn by one — lib/dan/contracts/test_terminals.py::test_status_events
- A blocked terminal refuses sends but accepts keys, and the screen shows the program’s supplied environment value — lib/dan/contracts/test_terminals.py::test_send_and_keys
- Waiting times out while working and returns done when work completes — lib/dan/contracts/test_terminals.py::test_wait
- Interrupting work returns stopped and the terminal reports idle — lib/dan/contracts/test_terminals.py::test_interrupt
- Normal exit reports the exit code, killing reports killed, and removal makes lookup fail with not_found — lib/dan/contracts/test_terminals.py::test_exit_kill_rm
- A kept terminal whose program dies by signal reports a lost event with reason signaled — lib/dan/contracts/test_terminals.py::test_lost

## promotion

- `Ccwko(proc, files, binary)` (dan.adapters.ccwko) runs `ccwko evaluate … --json` with no `--order`, passing one `--revision-of name=rev` for each entry of `revisions`, and writes the policy and results to JSON files it names on the command line — tests/unit/test_dan_adapters_ccwko.py::test_evaluate_answer
- `Ccwko.record_result` runs `ccwko result` with the result's single `--revision`, never `--revision-of`; only `evaluate` passes repeated `--revision-of name=revision` — tests/unit/test_dan_adapters_ccwko.py, lib/dan/contracts/test_promotion.py::test_evaluate
- A zero exit whose answer is a readable object with `ok: true` gives an `Evaluation`; anything else raises `PolicyFault` naming the outcome: the answer's `rule`, else `exit N`, `ok-false` or `unreadable-json`, and `missing-binary` when the program cannot start — tests/unit/test_dan_adapters_ccwko.py::test_evaluate_answer, tests/unit/test_dan_adapters_ccwko.py::test_evaluate_fault

## team memory

- The moot adapter reads a failed retire back from `moot_fact_timeline` data: a withdrawn or retired fact is `settled`, and an active one is `still active` — tests/unit/test_dan_team_memory_moot.py::test_decide_retire_outcome
- When the retire got no answer and the fact is still active, the moot adapter retires it once more, and a retry that works is `settled` — tests/unit/test_dan_team_memory_moot.py::test_decide_retire_outcome[timeout-active-retry]
- A fact not shown, another state, no facts list, null facts, null `meta` or a failed read is `unknown` — tests/unit/test_dan_team_memory_moot.py::test_decide_retire_outcome
- `completeness` is never read, and a reply with no `meta` key reads normally — tests/unit/test_dan_team_memory_moot.py::test_decide_retire_outcome[meta-incomplete], tests/unit/test_dan_team_memory_moot.py::test_decide_retire_outcome[refused-withdrawn]
- A retire that succeeds gets no read-back — tests/unit/test_dan_team_memory_moot.py::test_decide_retire_outcome[retire-succeeds]
- The files adapter's `decide` and `set_milestone_status` return `[]` — lib/dan/contracts/test_team_memory.py::test_decisions, lib/dan/contracts/test_team_memory.py::test_milestone_status
- `CodexQueueAdapter(proc, binary="codex")` (dan.adapters.codex_queue) delivers one message with `codex queue --thread <thread> --message <text>` through the process port and the configured binary; it inherits the caller's environment, so the caller supplies the team's `CODEX_HOME`; an unsuccessful delivery returns `False` — lib/dan/contracts/test_codex_queue.py

## CLI probe

- `NativeCliProbe.probe` passes the caller's timeout unchanged to the `--version` process, 30 seconds when omitted; a process timeout returns `DriverUnavailable` — tests/unit/test_dan_adapters_native_cli_probe.py::test_native_cli_probe_timeout
