- Contract modules import pytest and lower layers only — tests/unit/test_dan_layers.py::test_contract_dependencies
- Each suite loads its own program fixtures — tests/unit/test_dan_layers.py::test_contract_plugin

## clock

- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/clock.py::test_session_ids
- Both clocks run the wall, monotonic and sleep contracts in clock.py — lib/dan/contracts/clock.py::test_sleep

## files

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

## proc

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
