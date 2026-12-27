## clock

- Recurring work starts immediately and ends before the caller leaves its context — lib/dan/contracts/test_clock.py::test_periodic
- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/test_clock.py::test_session_ids
- Wall seconds and integer nanoseconds describe the same instant — lib/dan/contracts/test_clock.py::test_wall_units
- Nonnegative sleeps advance wall and monotonic time — lib/dan/contracts/test_clock.py::test_sleep
- Invalid durations raise ClockError — lib/dan/contracts/test_clock.py::test_invalid_sleep

## Tool commands

- Preserve the working directory, arguments, nonzero status and both text streams — lib/dan/contracts/test_tool_command.py::test_tool_output
- Report a missing executable as an OS error — lib/dan/contracts/test_tool_command.py::test_missing_command
- Reject an undecodable stream — lib/dan/contracts/test_tool_command.py::test_bad_text

## Index snapshots

- Look up symbol bounds and distinguish an empty result from an absent index — lib/dan/contracts/test_index_backup.py::test_index_nodes
- A snapshot copies committed contents to staging — lib/dan/contracts/test_index_backup.py::test_committed_snapshot
- Missing and corrupt sources raise an OS error — lib/dan/contracts/test_index_backup.py::test_unusable_source

## files

- Nanosecond timestamp updates preserve bytes and never follow the final link — lib/dan/contracts/test_files.py::test_set_times_ns
- Creating a relative symlink preserves its target and refuses replacement — lib/dan/contracts/test_files.py::test_create_link
- Files.create_exclusive(path, data) creates the record and returns True only when nothing is at path; when a file, folder or link (dangling included) is there it returns False and leaves it untouched; the record appears complete or not at all, never partial or empty — lib/dan/contracts/test_files_create_exclusive.py::test_create_exclusive
- A missing relative path raises FileError whose filename is the caller's spelling, on disk and in memory — lib/dan/contracts/test_files_error_name.py::test_missing_relative

- Directory clones preserve source bytes and leave an existing destination alone — lib/dan/contracts/test_files.py::test_clone_tree
- Binary lines preserve CR and invalid UTF-8 and directory probes distinguish absent paths — lib/dan/contracts/test_files.py::test_text_and_bytes
- A truncating run lock empties the file only once the lock is held; a try that does not get the lock, at once or after its timeout, leaves the file's bytes untouched — lib/dan/contracts/test_files.py::test_truncating_lock
- Normalized paths and streamed UTF-8 records retain physical line boundaries — lib/dan/contracts/test_files.py::test_resolve_and_stream_records
- Folder globs return paths including hidden names, while shell globs return strings and respect leading dots — lib/dan/contracts/test_files.py::test_glob_forms
- Build output directories can be inspected, moved whole and removed — lib/dan/contracts/test_files.py::test_output_tree
- Link metadata is available without following the target and locking a link excludes writers on its target — lib/dan/contracts/test_files.py::test_symlink_metadata
- Home expansion preserves shell spelling or normalizes strict paths — lib/dan/contracts/test_files.py::test_expanduser
- Writing a script retains its inode and sets permissions only when requested — lib/dan/contracts/test_files.py::test_script_write
- Writing a script through a symlink updates the target contents and mode without replacing the link or inode — lib/dan/contracts/test_files.py::test_script_through_link
- Hook file operations preserve links, glob roots, inode identity, locked appends and borrowed lock descriptors — lib/dan/contracts/test_files.py::test_hook_records
- Bytes are exact and UTF-8 text supports universal newlines and strict, ignore and replace decoding — lib/dan/contracts/test_files.py::test_text_and_bytes
- Byte windows start at the supplied offset and stop at the limit or EOF — lib/dan/contracts/test_files.py::test_byte_window
- Manifest reads preserve partial and unknown tables and distinguish binary from text newlines — lib/dan/contracts/test_files.py::test_manifest
- Decoding, TOML syntax and excessive nesting retain distinct errors and diagnostics — lib/dan/contracts/test_files.py::test_manifest_errors
- Atomic writes publish a fresh inode and support private and preserved permissions — lib/dan/contracts/test_files.py::test_atomic_publication
- Failed publication leaves the old contents and no temporary file — lib/dan/contracts/test_files.py::test_failed_write
- Append creates or extends the same file and metadata reports bytes and modification time — lib/dan/contracts/test_files.py::test_append_and_info
- Folder listings include hidden names in order and moving a record consumes its source exactly once — lib/dan/contracts/test_files.py::test_claim_and_remove
- Removal can tolerate a missing file and presence tracks the result — lib/dan/contracts/test_files.py::test_claim_and_remove
- Missing input raises FileError with errno and path — lib/dan/contracts/test_files.py::test_missing
- Writers and locks do not invent parents and files cannot be listed as folders — lib/dan/contracts/test_files.py::test_bad_parent
- Nonpositive bounds try once and existing-only probes never create or truncate a file — lib/dan/contracts/test_files.py::test_lock_probe
- Bounded waits expire without taking ownership and the next wait can succeed — lib/dan/contracts/test_files.py::test_lock_timeout
- A release before the deadline grants the waiting writer exclusive access — lib/dan/contracts/test_files.py::test_timed_handoff
- A blocking waiter takes over after release — lib/dan/contracts/test_files.py::test_blocking_handoff
- Lock tokens protect an inode across rewrites and become invalid on release — lib/dan/contracts/test_files.py::test_locked_record
- Private scratch copies retain mode, mtime and contents and cannot discard unrelated folders — lib/dan/contracts/test_files.py::test_private_copy
- is_file is true only for a regular file after following links; a fifo, a socket and a link to a fifo are false; link_mode answers the entry's type — lib/dan/contracts/test_files.py::test_regular_file_kind

## team

- Landing teams store work orders and log rows and deliver the requested notification arguments — tests/program/test_land_folders.py::test_landing_team_contract
- Managed seats use ledger inboxes and external assistants use team inboxes — lib/dan/contracts/test_team.py::test_session_inputs
- Launch flags and exports preserve manifest precedence, ordering and the v5.5 unset — lib/dan/contracts/test_team.py::test_launch_order
- Seat reads follow team.json changes and retain pre-v5.5 JJ_CONFIG — lib/dan/contracts/test_team.py::test_pre_v55_and_live_lanes
- A missing team.json gives the initialization diagnostic — lib/dan/contracts/test_team.py::test_missing_team_json
- Model overrides select the context window and blank flags are omitted — lib/dan/contracts/test_team.py::test_model_override_and_empty_flags
- The seat source supplies managed staff, launch targets, transcripts and lane paths — lib/dan/contracts/test_team.py::test_session_inputs
- Team settings retain their opening limit, trust path and installer result — lib/dan/contracts/test_team.py::test_session_machine
- Rendering writes the orchestrator role under the team home — lib/dan/contracts/test_team.py::test_session_roles
- Each session warning is delivered once with its text intact — lib/dan/contracts/test_team.py::test_session_warning
- LandingTeam declares heads_remote: str | None and local_only: bool, read from the manifest as runtime's Team reads them; it does not declare base, line, store or land_file — tests/unit/test_dan_ports_landing_team.py::test_landing_team_members
- RuntimePorts.agent_name_legacy is required; it does not fall back to agent_name — lib/dan/tests/test_runtime_ports.py::test_runtime_ports_label_fields

## patrol

- Lead lookup checks requests before work orders and the repository store — lib/dan/contracts/test_patrol.py::test_lead_tree_search_order
- Session evidence preserves lane state, waits, tree paths, holds, activity and branch audit groups; the patrol team carries the backup ref prefix and the integration branch — lib/dan/contracts/test_patrol.py::test_lane_evidence
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript
- Occupancy includes descendants and refreshes at each round boundary — lib/dan/contracts/test_patrol.py::test_occupancy_is_sampled_once_each_round
- landing_holds holds on an unreadable tree (a tree it cannot read counts as a hold, never as clear)

## proc

- A supervised command can return its unconverted stream once before its exit is collected — lib/dan/contracts/test_proc.py::test_whole_job_output

- Watched jobs forward stdout and stderr independently — lib/dan/contracts/test_proc.py::test_watch_separates_streams
- Supervised jobs can append both streams to the job log — lib/dan/contracts/test_proc.py::test_supervised_log
- Supervised children run at the requested scheduling priority where permitted — lib/dan/contracts/test_proc.py::test_supervised_priority
- A descendant snapshot identifies children before their parent exits — lib/dan/contracts/test_proc.py::test_descendants
- CPU samples are nonnegative when available and absent for a dead process — lib/dan/contracts/test_proc.py::test_signals
- Literal arguments, directory, environment, binary input, output routing and exit status survive a run — lib/dan/contracts/test_proc.py::test_run
- A failed launch and an expired deadline raise distinguishable process errors — lib/dan/contracts/test_proc.py::test_failures
- Detached sessions return pids and append both streams to the requested log — lib/dan/contracts/test_proc.py::test_detached
- A supervised job exposes lines, a non-destructive timed wait and a final signed exit code — lib/dan/contracts/test_proc.py::test_supervised
- Individual and group signals end live jobs and invalid pids never target groups — lib/dan/contracts/test_proc.py::test_signals
- Tree termination stops a child and its parent when process enumeration is available — lib/dan/contracts/test_proc.py::test_descendants
- When available, process birth has microsecond precision and guards against pid reuse — lib/dan/contracts/test_proc.py::test_signals
- held_signals(signums) blocks the signals for the scope and restores the previous mask on exit — lib/dan/contracts/test_proc.py::test_held_signals

## git

- Clone and linked checkout names follow origin or the shared repository folder without launching Git — lib/dan/contracts/test_git.py::test_checkout_name
- Short local branch names are selected by head prefix — lib/dan/contracts/test_git.py::test_ref_guards
- A named mirror remote must have a configured URL — lib/dan/contracts/test_git.py::test_settings
- The one-sided commit count and tip timestamp agree with the full history — lib/dan/contracts/test_git.py::test_history
- Hook Git queries preserve configuration overrides and tracked top-level names — lib/dan/contracts/test_git.py::test_hook_config_and_tracked_names
- Repository paths, object types, nested trees and raw blob bytes survive revision lookup — lib/dan/contracts/test_git.py::test_objects
- Branch checks and expected old ids protect ref creation, movement and deletion — lib/dan/contracts/test_git.py::test_ref_guards
- History preserves parent order, messages, dates, reachability, ranges and filters — lib/dan/contracts/test_git.py::test_history
- Search, raw changes and patches distinguish revisions without mutating the real index — lib/dan/contracts/test_git.py::test_diff
- Exact moves can be distinguished from separate additions and deletions — lib/dan/contracts/test_git.py::test_moves
- Private snapshots honor path exclusions without staging or moving HEAD — lib/dan/contracts/test_git.py::test_snapshot
- Unknown revisions fail without moving HEAD or registering a checkout — lib/dan/contracts/test_git.py::test_bad_revisions
- Merge previews combine independent edits to the same file — lib/dan/contracts/test_git.py::test_disjoint_edits
- The index, tracked changes, untracked names and working contents remain distinct — lib/dan/contracts/test_git.py::test_index
- Scoped cleanup removes ignored output only when requested and preserves tracked files — lib/dan/contracts/test_git.py::test_clean_generated_files
- Local settings, ignore rules, attributes and sparse paths follow repository state — lib/dan/contracts/test_git.py::test_settings
- Linked worktrees share refs, isolate files and protect dirty checkouts — lib/dan/contracts/test_git.py::test_worktrees
- Previewing a merge preserves HEAD and records both parents on a successful merge — lib/dan/contracts/test_git.py::test_merge
- A conflicting merge identifies paths, prevents tree writes and can be aborted — lib/dan/contracts/test_git.py::test_conflict
- Pick, revert, amend, reset and squash preserve their distinct index and history effects — lib/dan/contracts/test_git.py::test_replay
- A local validation clone can fetch, drop tracking refs and receive or delete check refs — lib/dan/contracts/test_git.py::test_check_clone
- files(repo, *, untracked=False, paths=(), literal=False): with literal=True each path is taken as written, so no glob and no ':' magic, under any GIT_*_PATHSPECS setting; without it, paths are git pathspecs and a leading ':' is git's short magic. FakeGit reads :x, :/x and ::x as x, and :!x and :^x as excludes, as git does — lib/dan/contracts/test_git.py::test_literal_files
- GitHistory.patch(repo, base, head=None, *, paths=(), context=3, binary=False, literal=False): with literal=True each path is read as written and the patch holds that path and the files under it, nothing else; the default reads paths as git pathspecs — lib/dan/contracts/test_git.py::test_patch_literal_paths
- Clean, restore, remove_files, stage and tree(paths=) take every path as written, with or without GIT_LITERAL_PATHSPECS in the caller's env: no pathspec magic, no wildcards; a path, ':'-led or bracketed included, names only that file or everything under that folder; for clean and restore '.' is the whole tree, and stage with no paths stages the whole tree — lib/dan/contracts/test_git.py::test_clean_restore_literal_paths, lib/dan/contracts/test_git.py::test_remove_files_tree_literal_paths, lib/dan/contracts/test_git.py::test_stage_literal_paths

## wuji

- Require at least Wuji 1.3.1, the release the team pins; `supported_version` refuses an older ccwuji with 'ccwuji X found; need 1.3.1 or later', and reject unreadable versions — lib/dan/tests/test_wuji.py::test_version_floor
- Initialize once and install a guard — lib/dan/contracts/test_wuji.py::test_setup
- Create and refresh a zone, commit paths and withdraw the resulting squash — lib/dan/contracts/test_wuji.py::test_zone
- Create a request, inspect it, widen and narrow it, add a need, release, save and remove it — lib/dan/contracts/test_wuji.py::test_folder
- Preserve partner tips on requests and refreshed zones until release — lib/dan/contracts/test_wuji.py::test_partners
- Refuse a conflicting join and resume resolution after the files are edited — lib/dan/contracts/test_wuji.py::test_conflict
- Fold a fix without losing the reviewed change identity — lib/dan/contracts/test_wuji.py::test_fold
- Require evidence on the exact landing and publication tips and support back-out and after-publish — lib/dan/contracts/test_wuji.py::test_publication
- Report conflicting paths on trial and actual merge — lib/dan/contracts/test_wuji.py::test_merge_conflict
- Surface contention without waiting on after-publish — lib/dan/contracts/test_wuji.py::test_busy
- Return origin movement as refusal data — lib/dan/contracts/test_wuji.py::test_origin_moved
- A conflicted zone replay pauses only that zone and can be resolved with the team actor — lib/dan/contracts/test_wuji.py::test_paused_zone

## ccjin

- Landing status preserves the selected checks and exit code — lib/dan/contracts/test_ccjin.py::test_landing_status_preserves_exit_and_selection
- Stream the selected landing checks to their caller — lib/dan/contracts/test_ccjin.py::test_landing_streams_the_selected_checks
- Refuse an implicit Jin 1 check selection — lib/dan/contracts/test_ccjin.py::test_refuse_implicit_selection
- Repeated prove attempts leave an unrecorded inventory empty and return exit 3 — lib/dan/contracts/test_ccjin.py::test_unrecorded
- Prove changed inputs and query a specific commit without running tests — lib/dan/contracts/test_ccjin.py::test_proof
- Retain a failed test's ID across a read — lib/dan/contracts/test_ccjin.py::test_failed_check
- Distinguish an unknown commit from failed tests — lib/dan/contracts/test_ccjin.py::test_unknown_commit
- Read legacy versions, check declarations, status and working or committed receipts — lib/dan/contracts/test_ccjin.py::test_receipts
- Run an ad hoc command as a legacy check — lib/dan/contracts/test_ccjin.py::test_command_check
- Preserve missing legacy selections, missing receipts and partial runs — lib/dan/contracts/test_ccjin.py::test_no_match
- Jin 2 reports work remaining, then reuses completed tests on the next batch — lib/dan/contracts/test_ccjin.py::test_batches
- Legacy prove refuses implicit selection without running checks — lib/dan/contracts/test_ccjin.py::test_legacy_selection_required
- Jin.proven's answer promises only exit (0 or 1, the process exit) and findings (a list); any other key is unpromised — lib/dan/integration/tests/test_ccjin_answer.py::test_proven, lib/dan/contracts/test_ccjin.py::test_proven

## panes

- A notification can be sent without waiting for the terminal process — lib/dan/contracts/test_panes.py::test_layout
- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/test_panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/test_panes.py::test_start_server
- A stopped session without a launcher reports server_start — lib/dan/contracts/test_panes.py::test_cannot_start
- Panes isolates workspaces, tabs and panes by session — lib/dan/contracts/test_panes.py::test_layout
- Agent identity, prompts, keys and reads address the same terminal — lib/dan/contracts/test_panes.py::test_agent_input
- Window targets resolve to a stable pane id and pid — lib/dan/contracts/test_panes.py::test_tmux_windows

## mailstore

- MailStore returns snapshots of queued messages — lib/dan/contracts/test_mailstore.py::test_queue_and_log
- Conditional delivery preserves a concurrent state change — lib/dan/contracts/test_mailstore.py::test_mark_guard
- Settling and releasing held mail apply only to the selected recipient — lib/dan/contracts/test_mailstore.py::test_hold_settle_release
- Drop explains each distinct refusal — lib/dan/contracts/test_mailstore.py::test_drop
- History excludes runtime commands — lib/dan/contracts/test_mailstore.py::test_history
- The deck and traffic reports can query mail without SQL — lib/dan/contracts/test_mailstore.py::test_deck_and_status

## launchd

- Queue launch requests target the installed job in the user domain — lib/dan/contracts/test_launchd.py::test_queue_kickstart
- Reinstall waits beyond 30 seconds for bootout and bootstrap — lib/dan/contracts/test_launchd.py::test_slow_reinstall
- A standalone unload that outlasts an explicit deadline returns false while the job is still visible — lib/dan/contracts/test_launchd.py::test_bootout_deadline
- Launchd distinguishes installed, loaded and running jobs — lib/dan/contracts/test_launchd.py::test_job_lifecycle
- Retiring a label removes aliases as well as its named plist — lib/dan/contracts/test_launchd.py::test_retire_unloaded_copies

## net

- Net preserves HTTP request headers and response bytes — lib/dan/contracts/test_net.py::test_moot_post_and_get
- Socket waits have a caller-supplied timeout — lib/dan/contracts/test_net.py::test_timeout
- moot_call waits up to its timeout keyword for MOOT (default 5 s, passed to Net.post); writers pass a longer timeout by keyword — lib/dan/tests/test_moot_call.py::test_moot_call

## Zone command dependencies

- Directory links can be identified and resolved even with a missing child — lib/dan/contracts/test_files.py::test_directory_link
- A prefixed temporary directory stays under the requested parent — lib/dan/contracts/test_files.py::test_named_temporary_folder
- Piped output can be drained after exit — lib/dan/contracts/test_proc.py::test_drain_after_exit
- A background reader delivers each line — lib/dan/contracts/test_proc.py::test_background_output
- interrupt_on_term covers SIGTERM, SIGHUP and SIGINT with one handler that raises SignalInterrupt carrying .signum, and restores all three after — lib/dan/contracts/test_proc.py::test_term_scope
- A snapshot works before the first commit — lib/dan/contracts/test_git.py::test_unborn_snapshot
- Receipt queries support JSON, displayed and direct commands — lib/dan/contracts/test_ccjin.py::test_legacy_answer
- The launcher can kickstart a loaded queue job — lib/dan/contracts/test_launchd.py::test_job_lifecycle
- Git reports paths touched since a request boundary, excluding partner histories — lib/dan/contracts/test_git.py::test_history
- Receipt counts distinguish an executed check from a reused answer — lib/dan/contracts/test_ccjin.py::test_receipt_counts
- An in-place write follows the existing file link and preserves the target inode — lib/dan/contracts/test_files.py::test_write_through_link
- Foreground and background readers split CR, LF and CRLF as text-mode lines — lib/dan/contracts/test_proc.py::test_stream_newlines

## Zone rules

- Jobs in a common package take turns on disk and in memory — lib/dan/contracts/test_zone.py::test_queue_packages
- Hang decisions, build times and test counts use supplied samples and output — lib/dan/contracts/test_zone.py::test_watch_and_counts
- ZoneRules.lock_wait_fault logs a lock-wait fault line for a queue-lock give-up under the tool given by tool= (ccdan slot when none is given; passed to buildq's slot/lock_wait_fault, and zone callers pass it) with the caller's purpose and outcome, naming the job's worktree when job= is given and the caller's folder otherwise (the same line within 60 seconds is not written again) — lib/dan/contracts/test_zone.py::test_lock_wait_fault
- ZoneRules.queue_lock(ports, q, ticket) holds Q/.lock for the body and frees it after; a busy lock past CODETEAM_BUILDQ_LOCK_WAIT raises LockStall naming the ticket — lib/dan/contracts/test_zone.py::test_queue_lock
- The zone fallback recognizes exact LF wait lines before a cached answer — lib/dan/contracts/test_zone.py::test_fallback_answer

## Guard locks

- Guard locks reject both dangling and existing links while ordinary queue locks follow them — lib/dan/contracts/test_files.py::test_guard_lock

## Scheduler

- Each scheduler receives the machine, mailbox and pane dependencies used for its delivery stamps — v2/tests/test_scheduler_deadlines.py::test_clear_then_resume_stamps_follow_prompt
- The current herdr label waits through a pending bootout while the old label checks only once — lib/dan/contracts/test_launchd.py::test_bootout_already_pending
- DocsQueue declares docs_is_done(team_root: Path, job_id: int) -> bool: whether a docs job id is at or below the done watermark in <team_root>/land/docs-queue.jsonl; docs_done stays — tests/unit/test_dan_ports_scheduler.py::test_docs_queue_docs_is_done_signature

## Deck and commands

- File metadata includes the agent transcript start time — lib/dan/contracts/test_files.py::test_text_and_bytes
- Message previews cap text at the storage boundary and exclude runtime commands — lib/dan/contracts/test_mailstore.py::test_deck_and_status
- Plugin pane queries inherit the socket and notifications omit the session sound — lib/dan/contracts/test_panes.py::test_plugin_inherits_socket
- A command can replace process and repository access independently — v2/tests/test_cmd_halt.py::test_cmd_halt
- Deck inputs can replace the mailbox independently of the clock — v2/tests/test_deck_collect_messages.py::CollectTests::test_incremental_messages_reuse_same_object_without_opening_unchanged_db
- DeckPorts carries cwd, which defaults to the current folder — tests/unit/test_dan_ports_deck.py::test_deck_ports_cwd

## Landing history

- Commit verification returns an empty result for unknown revisions and noncommit objects — lib/dan/contracts/test_git.py::test_verified_commit
- Git history reads preserve tree names, revision parents, squash refs, trailers and diffs — lib/dan/contracts/test_git.py::test_history_reads
- A version-checked request starts at the reported zone base — lib/dan/contracts/test_wuji.py::test_prechecked_request
- Omitting a later request preserves the original patch and change ID — lib/dan/contracts/test_wuji.py::test_squash_without
- Initialization writes evidence rules and guard setup refuses foreign hooks — lib/dan/contracts/test_wuji.py::test_guard_setup

## Session effects

- Touch preserves existing bytes and a new symbolic link resolves to its target — lib/dan/contracts/test_files.py::test_touch_and_link
- Backup exclusions keep every refused path in input order, including duplicates — lib/dan/contracts/test_files.py::test_backup_exclusions
- Capturing a process returns decoded text for both streams while preserving launch errors — lib/dan/contracts/test_proc.py::test_capture
- Checked commands inherit streams and raise with the failed command and status — lib/dan/contracts/test_proc.py::test_checked_command
- Direct child paths include hidden entries — lib/dan/contracts/test_files.py::test_claim_and_remove
- Group selection starts the checkout’s pytest entry and keeps the project import path — lib/dan/contracts/test_zone.py::test_kind_entry

- The Jin 2 job runs one detached proof with the caller's log, environment and priority — lib/dan/contracts/test_ccjin.py::test_start_prove
- Jin 2 file queries return only current registered tests and their result IDs — lib/dan/contracts/test_ccjin.py::test_tests_for
- WorktreePorts.git: GitWorktrees | GitRemotes | None = None, an optional git port for code that writes through dan.paths.write_excluded; runtime joins it for checkpoint reads
