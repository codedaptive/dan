- Contract modules import pytest and lower layers only — tests/unit/test_dan_layers.py::test_contract_dependencies
- Each suite loads its own program fixtures — tests/unit/test_dan_layers.py::test_contract_plugin

## clock

- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/test_clock.py::test_session_ids
- Both clocks run the wall, monotonic and sleep contracts in clock.py — lib/dan/contracts/test_clock.py::test_sleep

## Tool commands

- Preserve the working directory, arguments, nonzero status and both text streams — lib/dan/contracts/test_tool_command.py::test_tool_output
- Report a missing executable as an OS error — lib/dan/contracts/test_tool_command.py::test_missing_command
- Reject an undecodable stream — lib/dan/contracts/test_tool_command.py::test_bad_text

## Index snapshots

- Both snapshot implementations preserve committed contents — lib/dan/contracts/test_index_backup.py::test_committed_snapshot
- Missing and corrupt sources raise an OS error — lib/dan/contracts/test_index_backup.py::test_unusable_source

## files

- Nanosecond timestamp updates preserve bytes and never follow the final link — lib/dan/contracts/test_files.py::test_set_times_ns
- Directory clones preserve source bytes and leave an existing destination alone — lib/dan/contracts/test_files.py::test_clone_tree
- Normalized paths and streamed UTF-8 records retain physical line boundaries — lib/dan/contracts/test_files.py::test_resolve_and_stream_records
- Folder globs return paths including hidden names, while shell globs return strings and respect leading dots — lib/dan/contracts/test_files.py::test_glob_forms
- Home expansion preserves shell spelling or normalizes strict paths — lib/dan/contracts/test_files.py::test_expanduser
- Writing a script retains its inode and sets permissions only when requested — lib/dan/contracts/test_files.py::test_script_write
- Writing a script through a symlink updates the target contents and mode without replacing the link or inode — lib/dan/contracts/test_files.py::test_script_through_link
- Hook file operations preserve links, glob roots, inode identity, locked appends and borrowed lock descriptors — lib/dan/contracts/test_files.py::test_hook_records
- Both file implementations run the record and manifest contracts in files.py — lib/dan/contracts/test_files.py::test_manifest
- Both file implementations run the lock contracts on their corresponding clock — lib/dan/contracts/test_files.py::test_timed_handoff
- Private scratch copies retain mode, mtime and contents and cannot discard unrelated folders — lib/dan/contracts/test_files.py::test_private_copy
- A link reached after '..', and a chain of links before '..', resolve as realpath does: the resolved prefix is collapsed, never the spelled path — lib/dan/contracts/test_files_resolve.py::test_resolve_through_parent

## team

- Launch flags and exports preserve manifest precedence, ordering and the v5.5 unset — lib/dan/contracts/test_team.py::test_launch_order
- Seat reads follow team.json changes and a landing-off team's launch unsets JJ_CONFIG — lib/dan/contracts/test_team.py::test_landing_off_and_live_lanes
- A missing team.json gives the initialization diagnostic — lib/dan/contracts/test_team.py::test_missing_team_json
- Model overrides select the context window and blank flags are omitted — lib/dan/contracts/test_team.py::test_model_override_and_empty_flags
- The seat source supplies all seats separately from managed staff, launch targets, transcripts and lane paths — lib/dan/contracts/test_team.py::test_session_inputs
- Team settings retain their opening limit, trust path and installer result — lib/dan/contracts/test_team.py::test_session_machine
- Rendering writes the orchestrator role under the team home — lib/dan/contracts/test_team.py::test_session_roles
- Each session warning is delivered once with its text intact — lib/dan/contracts/test_team.py::test_session_warning
- `TeamPorts.env` carries the process CLAUDE_CONFIG_DIR value on both legs — lib/dan/contracts/test_team.py::test_process_env
- `launch_config` exports exactly one `CODETEAM_TEAM` row: the product when set, else the manifest stem — lib/dan/contracts/test_team.py::test_launch_order

## Team memory

- The repo memory contract runs against fake and files implementations. Central memory is MOOT only: the scope contract pairs a fake central store with repo files, and validation uses separate scratch MOOT stores for repo and central. `scratch_moot` fails closed on unproven isolation — lib/dan/contracts/program/test_team_memory_scopes.py, lib/dan/contracts/validation/test_team_memory.py, lib/dan/contracts/validation/test_team_memory_scopes.py
- Milestone status retains date and text on every leg. Fake and files keep `who`; MOOT returns `who` as the empty string. Each set retires the previous fact matching subject `<team>` and predicate `milestone status <team>` and stores the status text as the object — lib/dan/contracts/test_team_memory.py::test_milestone_status, tests/unit/test_dan_team_memory_moot.py
- Before serving, the scratch MOOT proves its `db list` and `db create` children: their environment holds the home keys under `<root>/home` and no `MOOT*`, `*ESTATE*` or other `XDG_*` key; their output names only paths starting with `<root>/` and HTTP(S) URLs; the estate folder and another new path appear under the root. Their opens outside the root are not observed — lib/dan/contracts/validation/scratch_moot.py
- A returned handoff retains its seat and text and its `written_at` falls within the write window on each leg — lib/dan/contracts/test_team_memory.py::test_handoff
- A date-only handoff reads as midnight UTC on the fake and files legs — lib/dan/contracts/test_team_memory.py::test_handoff_date_only
- Central memory refuses `ask` and `close`, naming the central scope and the repository's `questions.md`; question reads are empty — lib/dan/contracts/test_team_memory_scopes.py::test_central_refuses_questions
- Separate stores do not expose one another's records — lib/dan/contracts/test_team_memory.py::test_stores_apart

## Hook team

- The HookTeam contract runs against the program, fake and loop's lightweight `team_hook` — lib/dan/contracts/integration/test_hook_team.py::test_session, fixture lib/dan/contracts/integration/program/test_hook_team.py::hook_team
- `commands()` defaults `memory_check` to `MemoryCheckTable`, which returns `None` when allowed and a rule text when refused. A test needing a refusal supplies its own seat, seats, access and narrowing — lib/dan/contracts/test_memory_check.py::test_memory_check

## Fault log

- Fault records round-trip through a locked append, including concurrent appends — lib/dan/contracts/test_fault_log.py

## patrol

- Lead lookup checks requests before work orders and the repository store — lib/dan/contracts/test_patrol.py::test_lead_tree_search_order
- Session evidence preserves lane state, waits, tree paths, holds, activity and branch audit groups — lib/dan/contracts/test_patrol.py::test_lane_evidence
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript
- Occupancy includes descendants and refreshes at each round boundary — lib/dan/contracts/test_patrol.py::test_occupancy_is_sampled_once_each_round

## proc

- Literal arguments, directory, environment, binary input, output routing and exit status survive a run — lib/dan/contracts/integration/test_proc.py::test_run
- A failed launch and an expired deadline raise distinguishable process errors; at the deadline the whole tree is ended and the pipes are drained, and the call returns even when a process outside the tree still holds a pipe — lib/dan/contracts/test_proc.py::test_failures, lib/dan/contracts/integration/test_proc.py::test_run_deadline_ends_tree
- Detached sessions return pids and append both streams to the requested log — lib/dan/contracts/test_proc.py::test_detached
- A supervised job exposes lines, a non-destructive timed wait and a final signed exit code — lib/dan/contracts/test_proc.py::test_supervised
- Individual and group signals end live jobs and invalid pids never target groups — lib/dan/contracts/test_proc.py::test_signals
- Tree termination stops a child and its parent when process enumeration is available — lib/dan/contracts/integration/test_proc.py::test_descendants
- When available, process birth has microsecond precision and guards against pid reuse — lib/dan/contracts/test_proc.py::test_signals
- A live process's command line names its launch argument; an ended process gives None — lib/dan/contracts/test_proc.py::test_command
- A live process's working directory is the one it was launched in; an ended process gives None — lib/dan/contracts/integration/test_proc.py::test_cwd
- Children are the direct children only, not grandchildren — lib/dan/contracts/integration/test_proc.py::test_children
- Finding by command text returns a matching live process, never an ended one or the caller — lib/dan/contracts/integration/test_proc.py::test_find
- The fake kernel32 seam matches the real `Kernel32` on Windows — lib/dan/contracts/test_kernel32.py
- A job started with new_group=True leads its own process group, in FakeProc and the real adapter — lib/dan/contracts/test_proc.py::test_start_job_group
- Where the platform has no SIGKILL or SIGHUP, signals and run deadlines still end the job, in FakeProc and the real adapter — lib/dan/contracts/test_proc.py::test_missing_platform_signals
- On Windows, SIGINT and SIGBREAK reach a started group as a console break and the job exits with its own code — lib/dan/contracts/test_proc.py::test_windows_signal_started_group
- generate_console_ctrl_event delivers a break to a console process group, and the fake refuses an unknown group as the real one does — lib/dan/contracts/test_kernel32.py::test_generate_console_ctrl_event
- On Linux the real adapter's birth matches /proc for this process and a child — lib/dan/contracts/test_proc.py::test_birth_matches_procfs
- A child reading input under start_job(stdin_null=True) gets end-of-file and exits 0, in FakeProc and the real adapter (the adapter row holds a live pipe on fd 0; skipped on Windows) — lib/dan/contracts/test_proc_stdin_null.py::test_start_job_stdin_null
- pgid, parent and cwds answer a running process, None for a gone or invalid one, in FakeProc and the real adapter — lib/dan/contracts/integration/test_proc.py::test_pgid, lib/dan/contracts/integration/test_proc.py::test_parent, lib/dan/contracts/integration/test_proc.py::test_cwds
- The zombie rows of test_cwds and test_pgid, and test_parent's exited child (a zombie on Linux), run against the adapter on macOS and Linux and against FakeProc; Linux was checked by a probe on WSL — lib/dan/contracts/integration/test_proc.py::test_cwds, lib/dan/contracts/integration/test_proc.py::test_pgid, lib/dan/contracts/integration/test_proc.py::test_parent
- strict_snapshot answers None where the snapshot fails, in the fake and the real Kernel32 — lib/dan/contracts/test_kernel32.py::test_strict_snapshot

## Herdr app

- Whether herdr-app's command is installed: installed gives true, a missing binary gives false; it makes no claim about the window — lib/dan/contracts/integration/test_herdr_app.py::test_available
- Naming a space the app has keeps the last name under its id, as strings; an id the app does not have raises HerdrAppUnknown and names nothing — lib/dan/contracts/integration/test_herdr_app.py::test_name_space
- Naming a tab the app has keeps the last name under its id, as strings; an id the app does not have raises HerdrAppUnknown and names nothing — lib/dan/contracts/integration/test_herdr_app.py::test_name_tab
- An app refusal, a missing app or a run past the deadline raises HerdrAppError, never HerdrAppUnknown; a rename error means the name is not confirmed, and a hung-up rename may still land when the window resumes (on the fake and command legs nothing is named). The app-error, window-error and hung rows run on the fake and command legs only — lib/dan/contracts/integration/test_herdr_app.py::test_failure
- The suite runs against the real app only when its caller passes scratch ids in HERDR_APP_REAL_IDS=<space>,<tab> (the §16.6 observation); otherwise that leg is skipped — lib/dan/contracts/integration/test_herdr_app.py
- HerdrAppUnknown, a HerdrAppError, is raised by the fake and the command adapter when the app has no space or tab with the id (the app answers exit 1 with {"error": "no space \"<id>\""}) — lib/dan/contracts/integration/test_herdr_app.py::test_name_space, lib/dan/contracts/integration/test_herdr_app.py::test_name_tab

## git

- Commit verification rejects missing names and noncommit objects — lib/dan/contracts/test_git.py::test_verified_commit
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
- Detaching HEAD keeps staged and unstaged changes and leaves the branch where it was; when a change would be overwritten it raises GitError and HEAD stays on the branch, in FakeGit and the real git — lib/dan/contracts/test_git_detach.py::test_detach_keeps_changes
- Remote ref reads, pushes and branch fetches take a deadline; past it they raise GitError with its timeout set, in FakeGit and the real git — lib/dan/contracts/test_git_remote_deadline.py::test_remote_deadline
- Previewing a merge preserves HEAD and records both parents on a successful merge — lib/dan/contracts/test_git.py::test_merge
- A conflicting merge identifies paths, prevents tree writes and can be aborted — lib/dan/contracts/test_git.py::test_conflict
- Pick, revert, amend, reset and squash preserve their distinct index and history effects — lib/dan/contracts/test_git.py::test_replay
- A local validation clone can fetch, drop tracking refs and receive or delete check refs — lib/dan/contracts/test_git.py::test_check_clone
- FakeGit and the real git answer tracks_top('.') True when the repository tracks any file — lib/dan/contracts/test_git.py::test_tracks_top_root
- GitIndex.files ignores an inherited GIT_LITERAL_PATHSPECS, GIT_GLOB_PATHSPECS, GIT_NOGLOB_PATHSPECS or GIT_ICASE_PATHSPECS, shown on the real leg (the stand-in has no environment) — lib/dan/contracts/test_git.py::test_files_ignores_pathspec_environment

## wuji

- A nonempty Git index lock is preserved on refusal — lib/dan/contracts/test_wuji.py::test_nonempty_index
- The Wuji scenarios exercise the same operations against real Git repositories and in-memory trees — lib/dan/contracts/test_wuji.py::test_publication

## ccjin

- The program contract fixture selects the first executable `ccjin` on PATH whose first 4096 bytes do not contain `codeteam-slot`; if only queue wrappers are found, it fails rather than skipping. If no `ccjin` is installed, the fixture skips. The real leg gives Ting a short private folder for both `TMPDIR` and `CCTING_STATE_DIR`, so the server socket stays under Darwin's socket path limit, registers the Ting stop before `ccting init` runs, and fails an init with the tool's own diagnostic (stderr, else stdout) — lib/dan/contracts/program/test_ccjin.py::_real_ccjin
- Jin proves tests through the requested level, including a failing ZIT result above a passing ZUT — lib/dan/contracts/test_ccjin.py::test_prove
- An unrecorded project runs its single undeclared test at ZUT or RIT without refusal or fault; the RIT fixture places that test outside the zone — lib/dan/contracts/test_ccjin.py::test_unrecorded
- An unknown proof level returns exit 4 and names the unknown level — lib/dan/contracts/test_ccjin.py::test_unknown_level
- A proof with work remaining returns exit 5 after one invocation — lib/dan/contracts/test_ccjin.py::test_exit_5_returned_once

## panes

- The foreground leader determines agent identity even when argv is unavailable — lib/dan/contracts/test_panes.py::test_foreground_agent
- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/test_panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/test_panes.py::test_start_server
- A stopped session without a launcher reports server_start — lib/dan/contracts/test_panes.py::test_cannot_start
- Both pane implementations split, rename, run and close panes, notify, and list workspaces the same way — lib/dan/contracts/test_panes.py::test_layout

## Session ports

- A ContinuePorts built from FakeTerminals and FakeSeatRecord opens a working Terminals and answers a seat's recorded live address for a real Team; leaving out either opener raises a TypeError naming only that field; passing `draft` raises a TypeError — lib/dan/contracts/test_continue_ports.py::test_continue_ports

## terminals

- Core versions and generations meet the supported floor — lib/dan/contracts/test_terminals.py::test_version_floor
- Terminal creation, task, filtering and label updates preserve the five labels — lib/dan/contracts/test_terminals.py::test_run_labels
- Scripted statuses and transitions from working produce status and turn events — lib/dan/contracts/test_terminals.py::test_status_events
- Blocked input is refused while keys and screen output reach the agent — lib/dan/contracts/test_terminals.py::test_send_and_keys
- Wait distinguishes working timeout from done — lib/dan/contracts/test_terminals.py::test_wait
- Interrupt leaves working and reports stopped — lib/dan/contracts/test_terminals.py::test_interrupt
- Exit, kill, removal and unknown machine produce their specified outcomes — lib/dan/contracts/test_terminals.py::test_exit_kill_rm
- Both cores emit a signaled lost event for the terminal when its kept program is killed — lib/dan/contracts/test_terminals.py::test_lost
- No address is given out again after the core restarts, and the core stopping ends every open event stream (`take` drains, `ended` is True, nothing reaches it after the core is back): a removed terminal's and a live terminal's addresses never return, and the live one is gone — lib/dan/contracts/test_terminals.py::test_address_not_reused
- The opener row takes a session and runs on the in-memory core and on the suite's own scratch hc core, whose private session is named by argument, in the integration group — lib/dan/contracts/integration/test_terminals.py::test_open_terminals
- ensure and the session's opener reach one socket; after stop the opener reports core_unreachable — lib/dan/contracts/integration/test_hc_core.py::test_hc_core_session_socket
- Once a session's core is stopped, `list` and `get` of an earlier terminal raise core_unreachable; after `ensure`, `list` answers, the earlier terminal is not live and a new run is live, on the fake (`FakeHcCore({session: FakeTerminals()})`) and a private real hc (fixture `hc_core_terminals` gives core, session, opener) — lib/dan/contracts/integration/test_hc_core.py::test_hc_core_stop_ends_terminals
- Terminals.events returns an EventStream whose take(0) returns [] when no events are waiting and whose take(timeout) returns the waiting events — lib/dan/contracts/test_terminals.py::test_take
- A dead core socket raises TerminalError `core_unreachable` and a non-JSON reply raises `bad_reply`, from `version` and from `events`, on the real leg — lib/dan/contracts/test_terminals.py::test_socket_failures

## Transport

- The Transport suite delivers only to the recorded address, on the fake and on a real hc; a live terminal with the seat's labels gets nothing — lib/dan/contracts/test_transport.py::test_deliver_sends_to_recorded_address
- An absent seat (no run, an ended run, a finished terminal) is refused not_found — lib/dan/contracts/test_transport.py::test_deliver_refuses_absent_seat
- A blocked seat is refused blocked — lib/dan/contracts/test_transport.py::test_deliver_refuses_with_terminal_error_kind

## mailstore

- Only queued legacy broadcasts acquire the no-wake flag — lib/dan/contracts/test_mailstore.py::test_migrate_broadcast
- Both mailbox implementations preserve delivery guards — lib/dan/contracts/test_mailstore.py::test_mark_guard

## launchd

- A failed bootstrap retries once and reports the final diagnostic — lib/dan/contracts/test_launchd.py::test_bootstrap_retry
- Reinstall waits beyond 30 seconds for bootout and bootstrap — lib/dan/contracts/test_launchd.py::test_slow_reinstall
- A standalone unload that outlasts an explicit deadline returns false while the job is still visible — lib/dan/contracts/test_launchd.py::test_bootout_deadline
- Both job implementations report absent jobs and failed launches — lib/dan/contracts/test_launchd.py::test_absent_job
- Herdr job names escape underscores and UTF-8 bytes — lib/dan/tests/test_jobs.py::test_server_labels

## net

- Both transports send the requested bytes and headers — lib/dan/contracts/test_net.py::test_moot_post_and_get

## Landing docs

- A docs land note is kept with a None job and its landed squash is named by docs_folders — lib/dan/contracts/test_landing_docs.py::test_note_docs_land
- docs_folders gives {wo, squash, commit} for each landed squash whose job is None or at most the highest done, and leaves out a job above done and a squash never landed — lib/dan/contracts/test_landing_docs.py::test_docs_folders
- record_docs_landed returns the landed row's id — lib/dan/contracts/test_landing_docs.py::test_record_docs_landed

## Zone command dependencies

- Directory links can be identified and resolved even with a missing child — lib/dan/contracts/test_files.py::test_directory_link
- Resolve on a self-loop link raises FileError with errno ELOOP on both adapters, checked by errno only — lib/dan/contracts/test_files.py::test_resolve_loop
- A prefixed temporary directory stays under the requested parent — lib/dan/contracts/test_files.py::test_named_temporary_folder
- Piped output can be drained after exit — lib/dan/contracts/test_proc.py::test_drain_after_exit
- A background reader delivers each line — lib/dan/contracts/test_proc.py::test_background_output
- Leaving the interrupt scope restores SIGTERM behavior — lib/dan/contracts/test_proc.py::test_term_scope
- A snapshot works before the first commit — lib/dan/contracts/test_git.py::test_unborn_snapshot
- Receipt queries support JSON, displayed and direct commands — lib/dan/contracts/test_ccjin.py::test_legacy_answer
- The launcher can kickstart a loaded queue job — lib/dan/contracts/test_launchd.py::test_job_lifecycle
- Runner startup selects the GUI domain and isolates its session — lib/dan/contracts/test_launchd.py::test_runner_command
- Git reports paths touched since a request boundary, excluding partner histories — lib/dan/contracts/test_git.py::test_history
- Receipt counts distinguish an executed check from a reused answer — lib/dan/contracts/test_ccjin.py::test_receipt_counts
- An in-place write follows the existing file link and preserves the target inode — lib/dan/contracts/test_files.py::test_write_through_link
- Foreground and background readers split CR, LF and CRLF as text-mode lines — lib/dan/contracts/test_proc.py::test_stream_newlines

## Zone rules

- Jobs in a common package take turns on disk and in memory — lib/dan/contracts/test_zone.py::test_queue_packages
- Hang decisions, build times and test counts use supplied samples and output — lib/dan/contracts/test_zone.py::test_watch_and_counts

## Session effects

- Touch preserves existing bytes and a new symbolic link resolves to its target — lib/dan/contracts/test_files.py::test_touch_and_link
- Backup exclusions keep every refused path in input order, including duplicates — lib/dan/contracts/test_files.py::test_backup_exclusions
- Capturing a process returns decoded text for both streams while preserving launch errors — lib/dan/contracts/test_proc.py::test_capture
- Checked commands inherit streams and raise with the failed command and status — lib/dan/contracts/test_proc.py::test_checked_command
- Direct child paths include hidden entries — lib/dan/contracts/test_files.py::test_claim_and_remove
- Group selection starts the checkout’s pytest entry and keeps the project import path — lib/dan/contracts/test_zone.py::test_kind_entry

- The Jin 2 job runs one detached proof with the caller's log, environment and priority — lib/dan/contracts/test_ccjin.py::test_start_prove
- Jin 2 file queries return only current registered tests and their result IDs — lib/dan/contracts/test_ccjin.py::test_tests_for

## promotion

- The suite runs result recording and evaluation against `Ccwko` and `FakePolicy` over the fixtures in `$CCWKO_FIXTURES`, including ordered evaluation with producer revisions; the real result case records a single revision before evaluating per-name revisions. It skips, never passes, without fixtures and on a `Ccwko` leg without the binary. The fake skips lifecycle-only fixtures with no promotion operation; an order is no reason to skip — lib/dan/contracts/test_promotion.py::test_evaluate
- A fixture with no evaluate step gives one case per leg that skips with a reason — lib/dan/contracts/test_promotion.py::test_evaluate

## team memory retire outcomes

- Success rows prove the fake and the files adapter both return `[]` — lib/dan/contracts/test_team_memory.py::test_decisions, lib/dan/contracts/test_team_memory.py::test_milestone_status
- Retire-failure rows are fake-only (`failing_retire_memory`) — lib/dan/contracts/test_team_memory.py::test_fake_retire_outcomes
- One delivery contract runs against `CodexQueueAdapter` and `FakeCodexQueue`: a delivered message returns `True` and an undelivered one `False` — lib/dan/contracts/test_codex_queue.py
- A git history call and a ccwuji call on a missing folder report 'no folder at <path>', run against the real adapters through the program fixtures — lib/dan/contracts/test_no_folder.py
