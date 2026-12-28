- Contract modules import pytest and lower layers only — tests/unit/test_dan_layers.py::test_contract_dependencies
- Each suite loads its own program fixtures — tests/unit/test_dan_layers.py::test_contract_plugin
- Fixtures that build an adapter or a fake (busy_folder, held_busy_folder) live in the suite's program module; conftest only imports them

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
- Files.create_exclusive(path, data) creates the record and returns True only when nothing is at path; when a file, folder or link (dangling included) is there it returns False and leaves it untouched; a failed write leaves no file — lib/dan/contracts/test_files_create_exclusive.py::test_create_exclusive
- A missing relative path raises FileError whose filename is the caller's spelling, on disk and in memory — lib/dan/contracts/test_files_error_name.py::test_missing_relative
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
- is_file is true only for a regular file after following links; a fifo, a socket and a link to a fifo are false; link_mode answers the entry's type — lib/dan/contracts/test_files.py::test_regular_file_kind

## team

- Launch flags and exports preserve manifest precedence, ordering and the v5.5 unset — lib/dan/contracts/test_team.py::test_launch_order
- Seat reads follow team.json changes and retain pre-v5.5 JJ_CONFIG — lib/dan/contracts/test_team.py::test_pre_v55_and_live_lanes
- A missing team.json gives the initialization diagnostic — lib/dan/contracts/test_team.py::test_missing_team_json
- Model overrides select the context window and blank flags are omitted — lib/dan/contracts/test_team.py::test_model_override_and_empty_flags
- The seat source supplies managed staff, launch targets, transcripts and lane paths — lib/dan/contracts/test_team.py::test_session_inputs
- Team settings retain their opening limit, trust path and installer result — lib/dan/contracts/test_team.py::test_session_machine
- Rendering writes the orchestrator role under the team home — lib/dan/contracts/test_team.py::test_session_roles
- Each session warning is delivered once with its text intact — lib/dan/contracts/test_team.py::test_session_warning

## patrol

- Lead lookup checks requests before work orders and the repository store — lib/dan/contracts/test_patrol.py::test_lead_tree_search_order
- Session evidence preserves lane state, waits, tree paths, holds, activity and branch audit groups — lib/dan/contracts/test_patrol.py::test_lane_evidence
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript
- Occupancy includes descendants and refreshes at each round boundary — lib/dan/contracts/test_patrol.py::test_occupancy_is_sampled_once_each_round

## proc

- Literal arguments, directory, environment, binary input, output routing and exit status survive a run — lib/dan/contracts/test_proc.py::test_run
- A failed launch and an expired deadline raise distinguishable process errors — lib/dan/contracts/test_proc.py::test_failures
- Detached sessions return pids and append both streams to the requested log — lib/dan/contracts/test_proc.py::test_detached
- A supervised job exposes lines, a non-destructive timed wait and a final signed exit code — lib/dan/contracts/test_proc.py::test_supervised
- Individual and group signals end live jobs and invalid pids never target groups — lib/dan/contracts/test_proc.py::test_signals
- A process's parent pid is reported while it lives and None once it is gone (a zombie included, on macOS), and invalid pids raise a process error — lib/dan/contracts/test_proc.py::test_ppid
- The local adapter's parent pid is None for a zombie — lib/dan/contracts/test_proc.py::test_ppid_zombie
- Tree termination stops a child and its parent when process enumeration is available — lib/dan/contracts/test_proc.py::test_descendants
- When the process table read inside kill_tree fails (the 10 s bound runs out, or any other ps failure), kill_tree raises nothing. It prints one stderr line naming the pid and the error, sends the given signal to the root only (a root already gone is not an error), and returns. A bad pid still raises ProcessError first. Contract row: test_kill_tree_ps_deadline in lib/dan/contracts/test_proc_ps_deadline.py.
- When available, process birth has microsecond precision and guards against pid reuse — lib/dan/contracts/test_proc.py::test_signals
- The pump writes each chunk to the parent's fd 1 and fd 2 per stream, on the adapter and the fake (fake forwarded) — lib/dan/contracts/test_proc.py::test_pump_forwards_streams
- The process table read that descendants, ancestors and ppid use (dan.ports.ps_table.ps_table) is limited to PS_TIMEOUT_S, 10 s. When it runs out, the ps process group is killed and reaped. descendants and ancestors then raise ProcessError with timeout set, and ppid returns None. Each gives the same answer it gives for any other ps failure. Contract row: test_ps_deadline in lib/dan/contracts/test_proc_ps_deadline.py.
- A ProcAdapter given files, clock and home keeps a ps survivor record at state_root(home)/ps-survivor.json. While the recorded pid is alive, no ps starts: descendants and ancestors raise ProcessError naming the pid, and ppid returns None. A dead or malformed record is removed and ps runs. Contract row: test_ps_survivor_gate in lib/dan/contracts/test_proc_ps_deadline.py.
- A ps timeout whose child survived SIGKILL records that pid, ppid included, so the next read refuses without starting ps. Contract row: test_ps_survivor_timeout in lib/dan/contracts/test_proc_ps_deadline.py.
- PsSurvivor.live_pid() answers a pid only for a record {pid: int, started: finite float} whose pid is alive since started, and otherwise removes the record. save(pid) writes {pid, started: clock.now()} atomically, making its folder first. Contract rows: test_live_pid and test_save in lib/dan/contracts/test_ps_survivor.py.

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
- Previewing a merge preserves HEAD and records both parents on a successful merge — lib/dan/contracts/test_git.py::test_merge
- A conflicting merge identifies paths, prevents tree writes and can be aborted — lib/dan/contracts/test_git.py::test_conflict
- Pick, revert, amend, reset and squash preserve their distinct index and history effects — lib/dan/contracts/test_git.py::test_replay
- A local validation clone can fetch, drop tracking refs and receive or delete check refs — lib/dan/contracts/test_git.py::test_check_clone
- Clean, restore, remove_files, stage and tree(paths=) take every path as written, with or without GIT_LITERAL_PATHSPECS in the caller's env: no pathspec magic, no wildcards; a path, ':'-led or bracketed included, names only that file or everything under that folder; for clean and restore '.' is the whole tree, and stage with no paths stages the whole tree — lib/dan/contracts/test_git.py::test_clean_restore_literal_paths, lib/dan/contracts/test_git.py::test_remove_files_tree_literal_paths, lib/dan/contracts/test_git.py::test_stage_literal_paths

## wuji

- A nonempty Git index lock is preserved on refusal — lib/dan/contracts/test_wuji.py::test_nonempty_index
- The Wuji scenarios exercise the same operations against real Git repositories and in-memory trees — lib/dan/contracts/test_wuji.py::test_publication
- A publish from a repository whose base branch is checked out is refused as checked-out (exit 3, pushed false, the base branch and the checkout paths named, nothing moved), on the fake and on ccwuji, as the same WujiRefused the adapter raises — lib/dan/contracts/test_wuji.py::test_publish_checked_out
- A lock held past any bound is waited out, and save_push answers in ccwuji 1.3.1's shape (saved a path/change list, kept and reason null, no-remote exits 2 before saving) — lib/dan/contracts/program/test_wuji.py::test_lock_wait_fault (rows unbounded, bound-under, bound-over), lib/dan/contracts/program/test_wuji.py::test_workflow_lock_wait_bound, lib/dan/integration/tests/test_wuji_save_push.py::test_save_push
- Except test_publish_checked_out, the real-ccwuji scenarios publish from a repository whose HEAD is detached, as in a team whose base branch is not checked out in the publishing repo — lib/dan/contracts/test_wuji.py::test_publication, lib/dan/contracts/test_wuji.py::test_origin_moved, lib/dan/contracts/test_wuji.py::test_paused_zone
- After a partnered join, on ccwuji, memory and linked, status reports the base as the pre-join zone tip, no partners and zone_moved False; the linked checkout holds the folder's sparse paths with the joined text and none of the partner's files — lib/dan/contracts/test_wuji_join_partnered.py::test_join_partnered, lib/dan/contracts/test_wuji_join_partnered.py::test_join_partnered_checkout

## ccjin

- Repeated prove attempts leave an unrecorded inventory empty and return exit 3 — lib/dan/contracts/test_ccjin.py::test_unrecorded
- Jin 2 and its fake exercise one proof contract — lib/dan/contracts/test_ccjin.py::test_proof
- The receipt extension runs against legacy ccjin and its own fake — lib/dan/contracts/test_ccjin.py::test_receipts
- Jin 2 reports work remaining, then reuses completed tests on the next batch — lib/dan/contracts/test_ccjin.py::test_batches
- Legacy prove refuses implicit selection without running checks — lib/dan/contracts/test_ccjin.py::test_legacy_selection_required

## panes

- The foreground leader determines agent identity even when argv is unavailable — lib/dan/contracts/test_panes.py::test_foreground_agent
- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/test_panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/test_panes.py::test_start_server
- A stopped session without a launcher reports server_start — lib/dan/contracts/test_panes.py::test_cannot_start
- Both pane implementations expose the same layout changes — lib/dan/contracts/test_panes.py::test_layout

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

## Zone command dependencies

- Directory links can be identified and resolved even with a missing child — lib/dan/contracts/test_files.py::test_directory_link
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
