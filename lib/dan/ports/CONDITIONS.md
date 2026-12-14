## clock

- Recurring work starts immediately and ends before the caller leaves its context — lib/dan/contracts/clock.py::test_periodic
- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/clock.py::test_session_ids
- Wall seconds and integer nanoseconds describe the same instant — lib/dan/contracts/clock.py::test_wall_units
- Nonnegative sleeps advance wall and monotonic time — lib/dan/contracts/clock.py::test_sleep
- Invalid durations raise ClockError — lib/dan/contracts/clock.py::test_invalid_sleep

## files

- Folder globs return paths including hidden names, while shell globs return strings and respect leading dots — lib/dan/contracts/files.py::test_glob_forms
- Build output directories can be inspected, moved whole and removed — lib/dan/contracts/files.py::test_output_tree
- Link metadata is available without following the target and locking a link excludes writers on its target — lib/dan/contracts/files.py::test_symlink_metadata
- Home expansion preserves shell spelling or normalizes strict paths — lib/dan/contracts/files.py::test_expanduser
- Writing a script retains its inode and sets permissions only when requested — lib/dan/contracts/files.py::test_script_write
- Writing a script through a symlink updates the target contents and mode without replacing the link or inode — lib/dan/contracts/files.py::test_script_through_link
- Hook file operations preserve links, glob roots, inode identity, locked appends and borrowed lock descriptors — lib/dan/contracts/files.py::test_hook_records
- Bytes are exact and UTF-8 text supports universal newlines and strict, ignore and replace decoding — lib/dan/contracts/files.py::test_text_and_bytes
- Byte windows start at the supplied offset and stop at the limit or EOF — lib/dan/contracts/files.py::test_byte_window
- Manifest reads preserve partial and unknown tables and distinguish binary from text newlines — lib/dan/contracts/files.py::test_manifest
- Decoding, TOML syntax and excessive nesting retain distinct errors and diagnostics — lib/dan/contracts/files.py::test_manifest_errors
- Atomic writes publish a fresh inode and support private and preserved permissions — lib/dan/contracts/files.py::test_atomic_publication
- Failed publication leaves the old contents and no temporary file — lib/dan/contracts/files.py::test_failed_write
- Append creates or extends the same file and metadata reports bytes and modification time — lib/dan/contracts/files.py::test_append_and_info
- Folder listings include hidden names in order and moving a record consumes its source exactly once — lib/dan/contracts/files.py::test_claim_and_remove
- Removal can tolerate a missing file and presence tracks the result — lib/dan/contracts/files.py::test_claim_and_remove
- Missing input raises FileError with errno and path — lib/dan/contracts/files.py::test_missing
- Writers and locks do not invent parents and files cannot be listed as folders — lib/dan/contracts/files.py::test_bad_parent
- Nonpositive bounds try once and existing-only probes never create or truncate a file — lib/dan/contracts/files.py::test_lock_probe
- Bounded waits expire without taking ownership and the next wait can succeed — lib/dan/contracts/files.py::test_lock_timeout
- A release before the deadline grants the waiting writer exclusive access — lib/dan/contracts/files.py::test_timed_handoff
- A blocking waiter takes over after release — lib/dan/contracts/files.py::test_blocking_handoff
- Lock tokens protect an inode across rewrites and become invalid on release — lib/dan/contracts/files.py::test_locked_record
- Private scratch copies retain mode, mtime and contents and cannot discard unrelated folders — lib/dan/contracts/files.py::test_private_copy

## team

- Launch flags and exports preserve manifest precedence, ordering and the v5.5 unset — lib/dan/contracts/team.py::test_launch_order
- Seat reads follow team.json changes and retain pre-v5.5 JJ_CONFIG — lib/dan/contracts/team.py::test_pre_v55_and_live_lanes
- A missing team.json gives the initialization diagnostic — lib/dan/contracts/team.py::test_missing_team_json
- Model overrides select the context window and blank flags are omitted — lib/dan/contracts/team.py::test_model_override_and_empty_flags
- The seat source supplies managed staff, launch targets, transcripts and lane paths — lib/dan/contracts/team.py::test_session_inputs
- Team settings retain their opening limit, trust path and installer result — lib/dan/contracts/team.py::test_session_machine
- Rendering writes the orchestrator role under the team home — lib/dan/contracts/team.py::test_session_roles
- Each session warning is delivered once with its text intact — lib/dan/contracts/team.py::test_session_warning

## proc

- Watched jobs forward stdout and stderr independently — lib/dan/contracts/proc.py::test_watch_separates_streams
- Supervised jobs can append both streams to the job log — lib/dan/contracts/proc.py::test_supervised_log
- Supervised children run at the requested scheduling priority where permitted — lib/dan/contracts/proc.py::test_supervised_priority
- A descendant snapshot identifies children before their parent exits — lib/dan/contracts/proc.py::test_descendants
- CPU samples are nonnegative when available and absent for a dead process — lib/dan/contracts/proc.py::test_signals
- Literal arguments, directory, environment, binary input, output routing and exit status survive a run — lib/dan/contracts/proc.py::test_run
- A failed launch and an expired deadline raise distinguishable process errors — lib/dan/contracts/proc.py::test_failures
- Detached sessions return pids and append both streams to the requested log — lib/dan/contracts/proc.py::test_detached
- A supervised job exposes lines, a non-destructive timed wait and a final signed exit code — lib/dan/contracts/proc.py::test_supervised
- Individual and group signals end live jobs and invalid pids never target groups — lib/dan/contracts/proc.py::test_signals
- Tree termination stops a child and its parent when process enumeration is available — lib/dan/contracts/proc.py::test_descendants
- When available, process birth has microsecond precision and guards against pid reuse — lib/dan/contracts/proc.py::test_signals

## git

- Hook Git queries preserve configuration overrides and tracked top-level names — lib/dan/contracts/git.py::test_hook_config_and_tracked_names
- Repository paths, object types, nested trees and raw blob bytes survive revision lookup — lib/dan/contracts/git.py::test_objects
- Branch checks and expected old ids protect ref creation, movement and deletion — lib/dan/contracts/git.py::test_ref_guards
- History preserves parent order, messages, dates, reachability, ranges and filters — lib/dan/contracts/git.py::test_history
- Search, raw changes and patches distinguish revisions without mutating the real index — lib/dan/contracts/git.py::test_diff
- Exact moves can be distinguished from separate additions and deletions — lib/dan/contracts/git.py::test_moves
- Private snapshots honor path exclusions without staging or moving HEAD — lib/dan/contracts/git.py::test_snapshot
- Unknown revisions fail without moving HEAD or registering a checkout — lib/dan/contracts/git.py::test_bad_revisions
- Merge previews combine independent edits to the same file — lib/dan/contracts/git.py::test_disjoint_edits
- The index, tracked changes, untracked names and working contents remain distinct — lib/dan/contracts/git.py::test_index
- Local settings, ignore rules, attributes and sparse paths follow repository state — lib/dan/contracts/git.py::test_settings
- Linked worktrees share refs, isolate files and protect dirty checkouts — lib/dan/contracts/git.py::test_worktrees
- Previewing a merge preserves HEAD and records both parents on a successful merge — lib/dan/contracts/git.py::test_merge
- A conflicting merge identifies paths, prevents tree writes and can be aborted — lib/dan/contracts/git.py::test_conflict
- Pick, revert, amend, reset and squash preserve their distinct index and history effects — lib/dan/contracts/git.py::test_replay
- A local validation clone can fetch, drop tracking refs and receive or delete check refs — lib/dan/contracts/git.py::test_check_clone

## wuji

- Require at least Wuji 0.9.4 and reject unreadable versions — lib/dan/tests/test_wuji.py::test_version_floor
- Initialize once and install a guard — lib/dan/contracts/wuji.py::test_setup
- Create and refresh a zone, commit paths and withdraw the resulting squash — lib/dan/contracts/wuji.py::test_zone
- Create a request, inspect it, widen and narrow it, add a need, release, save and remove it — lib/dan/contracts/wuji.py::test_folder
- Preserve partner tips on requests and refreshed zones until release — lib/dan/contracts/wuji.py::test_partners
- Refuse a conflicting join and resume resolution after the files are edited — lib/dan/contracts/wuji.py::test_conflict
- Fold a fix without losing the reviewed change identity — lib/dan/contracts/wuji.py::test_fold
- Require evidence on the exact landing and publication tips and support back-out and after-publish — lib/dan/contracts/wuji.py::test_publication
- Report conflicting paths on trial and actual merge — lib/dan/contracts/wuji.py::test_merge_conflict
- Surface contention without waiting on after-publish — lib/dan/contracts/wuji.py::test_busy
- Return origin movement as refusal data — lib/dan/contracts/wuji.py::test_origin_moved
- A conflicted zone replay pauses only that zone and can be resolved with the team actor — lib/dan/contracts/wuji.py::test_paused_zone

## ccjin

- Repeated prove attempts leave an unrecorded inventory empty and return exit 3 — lib/dan/contracts/ccjin.py::test_unrecorded
- Prove changed inputs and query a specific commit without running tests — lib/dan/contracts/ccjin.py::test_proof
- Retain a failed test's ID across a read — lib/dan/contracts/ccjin.py::test_failed_check
- Distinguish an unknown commit from failed tests — lib/dan/contracts/ccjin.py::test_unknown_commit
- Read legacy versions, check declarations, status and working or committed receipts — lib/dan/contracts/ccjin.py::test_receipts
- Run an ad hoc command as a legacy check — lib/dan/contracts/ccjin.py::test_command_check
- Preserve missing legacy selections, missing receipts and partial runs — lib/dan/contracts/ccjin.py::test_no_match
- Jin 2 reports work remaining, then reuses completed tests on the next batch — lib/dan/contracts/ccjin.py::test_batches
- Legacy prove refuses implicit selection without running checks — lib/dan/contracts/ccjin.py::test_legacy_selection_required

## panes

- A notification can be sent without waiting for the terminal process — lib/dan/contracts/panes.py::test_layout
- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/panes.py::test_start_server
- A stopped session without a launcher reports server_start — lib/dan/contracts/panes.py::test_cannot_start
- Panes isolates workspaces, tabs and panes by session — lib/dan/contracts/panes.py::test_layout
- Agent identity, prompts, keys and reads address the same terminal — lib/dan/contracts/panes.py::test_agent_input
- Window targets resolve to a stable pane id and pid — lib/dan/contracts/panes.py::test_tmux_windows

## mailstore

- MailStore returns snapshots of queued messages — lib/dan/contracts/mailstore.py::test_queue_and_log
- Conditional delivery preserves a concurrent state change — lib/dan/contracts/mailstore.py::test_mark_guard
- Settling and releasing held mail apply only to the selected recipient — lib/dan/contracts/mailstore.py::test_hold_settle_release
- Drop explains each distinct refusal — lib/dan/contracts/mailstore.py::test_drop
- History excludes runtime commands — lib/dan/contracts/mailstore.py::test_history
- The deck and traffic reports can query mail without SQL — lib/dan/contracts/mailstore.py::test_deck_and_status

## launchd

- Queue launch requests target the installed job in the user domain — lib/dan/contracts/launchd.py::test_queue_kickstart
- Reinstall waits beyond 30 seconds for bootout and bootstrap — lib/dan/contracts/launchd.py::test_slow_reinstall
- A standalone unload that outlasts an explicit deadline returns false while the job is still visible — lib/dan/contracts/launchd.py::test_bootout_deadline
- Launchd distinguishes installed, loaded and running jobs — lib/dan/contracts/launchd.py::test_job_lifecycle
- Retiring a label removes aliases as well as its named plist — lib/dan/contracts/launchd.py::test_retire_unloaded_copies

## net

- Net preserves HTTP request headers and response bytes — lib/dan/contracts/net.py::test_moot_post_and_get
- Socket waits have a caller-supplied timeout — lib/dan/contracts/net.py::test_timeout
