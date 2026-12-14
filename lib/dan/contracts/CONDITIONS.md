- Contract modules import pytest and lower layers only — tests/unit/test_dan_layers.py::test_contract_dependencies
- Each suite loads its own program fixtures — tests/unit/test_dan_layers.py::test_contract_plugin

## clock

- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/clock.py::test_session_ids
- Both clocks run the wall, monotonic and sleep contracts in clock.py — lib/dan/contracts/clock.py::test_sleep

## files

- Normalized paths and streamed UTF-8 records retain physical line boundaries — lib/dan/contracts/files.py::test_resolve_and_stream_records
- Folder globs return paths including hidden names, while shell globs return strings and respect leading dots — lib/dan/contracts/files.py::test_glob_forms
- Home expansion preserves shell spelling or normalizes strict paths — lib/dan/contracts/files.py::test_expanduser
- Writing a script retains its inode and sets permissions only when requested — lib/dan/contracts/files.py::test_script_write
- Writing a script through a symlink updates the target contents and mode without replacing the link or inode — lib/dan/contracts/files.py::test_script_through_link
- Hook file operations preserve links, glob roots, inode identity, locked appends and borrowed lock descriptors — lib/dan/contracts/files.py::test_hook_records
- Both file implementations run the record and manifest contracts in files.py — lib/dan/contracts/files.py::test_manifest
- Both file implementations run the lock contracts on their corresponding clock — lib/dan/contracts/files.py::test_timed_handoff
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

## patrol

- Lead lookup checks requests before work orders and the repository store — lib/dan/contracts/patrol.py::test_lead_tree_search_order
- Session evidence preserves lane state, waits, tree paths, holds, activity and branch audit groups — lib/dan/contracts/patrol.py::test_lane_evidence
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/patrol.py::test_lane_states_follow_transcript
- Occupancy includes descendants and refreshes at each round boundary — lib/dan/contracts/patrol.py::test_occupancy_is_sampled_once_each_round

## proc

- Literal arguments, directory, environment, binary input, output routing and exit status survive a run — lib/dan/contracts/proc.py::test_run
- A failed launch and an expired deadline raise distinguishable process errors — lib/dan/contracts/proc.py::test_failures
- Detached sessions return pids and append both streams to the requested log — lib/dan/contracts/proc.py::test_detached
- A supervised job exposes lines, a non-destructive timed wait and a final signed exit code — lib/dan/contracts/proc.py::test_supervised
- Individual and group signals end live jobs and invalid pids never target groups — lib/dan/contracts/proc.py::test_signals
- Tree termination stops a child and its parent when process enumeration is available — lib/dan/contracts/proc.py::test_descendants
- When available, process birth has microsecond precision and guards against pid reuse — lib/dan/contracts/proc.py::test_signals

## git

- Commit verification rejects missing names and noncommit objects — lib/dan/contracts/git.py::test_verified_commit
- The one-sided commit count and tip timestamp agree with the full history — lib/dan/contracts/git.py::test_history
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

- The Wuji scenarios exercise the same operations against real Git repositories and in-memory trees — lib/dan/contracts/wuji.py::test_publication

## ccjin

- Repeated prove attempts leave an unrecorded inventory empty and return exit 3 — lib/dan/contracts/ccjin.py::test_unrecorded
- Jin 2 and its fake exercise one proof contract — lib/dan/contracts/ccjin.py::test_proof
- The receipt extension runs against legacy ccjin and its own fake — lib/dan/contracts/ccjin.py::test_receipts
- Jin 2 reports work remaining, then reuses completed tests on the next batch — lib/dan/contracts/ccjin.py::test_batches
- Legacy prove refuses implicit selection without running checks — lib/dan/contracts/ccjin.py::test_legacy_selection_required

## panes

- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/panes.py::test_start_server
- A stopped session without a launcher reports server_start — lib/dan/contracts/panes.py::test_cannot_start
- Both pane implementations expose the same layout changes — lib/dan/contracts/panes.py::test_layout

## mailstore

- Both mailbox implementations preserve delivery guards — lib/dan/contracts/mailstore.py::test_mark_guard

## launchd

- Reinstall waits beyond 30 seconds for bootout and bootstrap — lib/dan/contracts/launchd.py::test_slow_reinstall
- A standalone unload that outlasts an explicit deadline returns false while the job is still visible — lib/dan/contracts/launchd.py::test_bootout_deadline
- Both job implementations report absent jobs and failed launches — lib/dan/contracts/launchd.py::test_absent_job
- Herdr job names escape underscores and UTF-8 bytes — lib/dan/tests/test_jobs.py::test_server_labels

## net

- Both transports send the requested bytes and headers — lib/dan/contracts/net.py::test_moot_post_and_get

## Zone command dependencies

- Directory links can be identified and resolved even with a missing child — lib/dan/contracts/files.py::test_directory_link
- A prefixed temporary directory stays under the requested parent — lib/dan/contracts/files.py::test_named_temporary_folder
- Piped output can be drained after exit — lib/dan/contracts/proc.py::test_drain_after_exit
- A background reader delivers each line — lib/dan/contracts/proc.py::test_background_output
- Leaving the interrupt scope restores SIGTERM behavior — lib/dan/contracts/proc.py::test_term_scope
- A snapshot works before the first commit — lib/dan/contracts/git.py::test_unborn_snapshot
- Receipt queries support JSON, displayed and direct commands — lib/dan/contracts/ccjin.py::test_legacy_answer
- The launcher can kickstart a loaded queue job — lib/dan/contracts/launchd.py::test_job_lifecycle
- Runner startup selects the GUI domain and isolates its session — lib/dan/contracts/launchd.py::test_runner_command
- Git reports paths touched since a request boundary, excluding partner histories — lib/dan/contracts/git.py::test_history
- Receipt counts distinguish an executed check from a reused answer — lib/dan/contracts/ccjin.py::test_receipt_counts
- An in-place write follows the existing file link and preserves the target inode — lib/dan/contracts/files.py::test_write_through_link
- Foreground and background readers split CR, LF and CRLF as text-mode lines — lib/dan/contracts/proc.py::test_stream_newlines

## Zone rules

- Jobs in a common package take turns on disk and in memory — lib/dan/contracts/zone.py::test_queue_packages
- Hang decisions, build times and test counts use supplied samples and output — lib/dan/contracts/zone.py::test_watch_and_counts
