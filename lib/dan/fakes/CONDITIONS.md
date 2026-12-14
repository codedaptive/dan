## clock

- Sleeping advances the in-memory wall and elapsed clocks together — lib/dan/contracts/clock.py::test_sleep

## files

- Bytes and metadata survive appends — lib/dan/contracts/files.py::test_append_and_info
- A second read sees new manifest contents — lib/dan/contracts/files.py::test_manifest
- Names and held inodes have separate lifetimes — lib/dan/contracts/files.py::test_locked_record
- Contended bounded waits advance virtual time to expiry — lib/dan/contracts/files.py::test_lock_timeout
- A scheduled release wakes the waiter before expiry — lib/dan/contracts/files.py::test_timed_handoff
- Unbounded waits can be released by another thread — lib/dan/contracts/files.py::test_blocking_handoff
- Private scratch copies retain mode, mtime and contents and cannot discard unrelated folders — lib/dan/contracts/files.py::test_private_copy

## proc

- Literal arguments, directory, environment, binary input, output routing and exit status survive a run — lib/dan/contracts/proc.py::test_run[fake]
- A failed launch and an expired deadline raise distinguishable process errors — lib/dan/contracts/proc.py::test_failures[fake]
- Detached sessions return pids and append both streams to the requested log — lib/dan/contracts/proc.py::test_detached[fake]
- A supervised job exposes lines, a non-destructive timed wait and a final signed exit code — lib/dan/contracts/proc.py::test_supervised[fake]
- Individual and group signals end live jobs and invalid pids never target groups — lib/dan/contracts/proc.py::test_signals[fake]
- Tree termination stops a child and its parent when process enumeration is available — lib/dan/contracts/proc.py::test_descendants[fake]
- When available, process birth has microsecond precision and guards against pid reuse — lib/dan/contracts/proc.py::test_signals

## git

- Repository paths, object types, nested trees and raw blob bytes survive revision lookup — lib/dan/contracts/git.py::test_objects[fake]
- Branch checks and expected old ids protect ref creation, movement and deletion — lib/dan/contracts/git.py::test_ref_guards[fake]
- History preserves parent order, messages, dates, reachability, ranges and filters — lib/dan/contracts/git.py::test_history[fake]
- Search, raw changes and patches distinguish revisions without mutating the real index — lib/dan/contracts/git.py::test_diff[fake]
- Exact moves can be distinguished from separate additions and deletions — lib/dan/contracts/git.py::test_moves[fake]
- Private snapshots honor path exclusions without staging or moving HEAD — lib/dan/contracts/git.py::test_snapshot[fake]
- Unknown revisions fail without moving HEAD or registering a checkout — lib/dan/contracts/git.py::test_bad_revisions[fake]
- Merge previews combine independent edits to the same file — lib/dan/contracts/git.py::test_disjoint_edits[fake]
- The index, tracked changes, untracked names and working contents remain distinct — lib/dan/contracts/git.py::test_index[fake]
- Local settings, ignore rules, attributes and sparse paths follow repository state — lib/dan/contracts/git.py::test_settings[fake]
- Linked worktrees share refs, isolate files and protect dirty checkouts — lib/dan/contracts/git.py::test_worktrees[fake]
- Previewing a merge preserves HEAD and records both parents on a successful merge — lib/dan/contracts/git.py::test_merge[fake]
- A conflicting merge identifies paths, prevents tree writes and can be aborted — lib/dan/contracts/git.py::test_conflict[fake]
- Pick, revert, amend, reset and squash preserve their distinct index and history effects — lib/dan/contracts/git.py::test_replay[fake]
- A local validation clone can fetch, drop tracking refs and receive or delete check refs — lib/dan/contracts/git.py::test_check_clone[fake]

## wuji

- Each Wuji instance keeps configuration and worktrees in memory — lib/dan/contracts/wuji.py::test_setup
- Temporary extra paths can be discarded without removing the request — lib/dan/contracts/wuji.py::test_folder
- Partner tips come from committed zone state — lib/dan/contracts/wuji.py::test_partners
- Conflicting versions of one file pause a join until resolved — lib/dan/contracts/wuji.py::test_conflict
- A folded request changes the patch under the same change ID — lib/dan/contracts/wuji.py::test_fold
- Landing consumes evidence for the selected commit and back-out restores the base — lib/dan/contracts/wuji.py::test_publication
- A concurrent origin change invalidates publication — lib/dan/contracts/wuji.py::test_origin_moved
- A zone replay conflict leaves completed moves intact and blocks squash until resolution — lib/dan/contracts/wuji.py::test_paused_zone

## ccjin

- Repeated prove attempts leave an unrecorded inventory empty and return exit 3 — lib/dan/contracts/ccjin.py::test_unrecorded
- Jin evaluates covered files and keeps old commit answers separate from working inputs — lib/dan/contracts/ccjin.py::test_proof
- Failed checks retain their result until inputs change — lib/dan/contracts/ccjin.py::test_failed_check
- An ad hoc command evaluates its own inputs — lib/dan/contracts/ccjin.py::test_command_check
- Jin 2 reports work remaining, then reuses completed tests on the next batch — lib/dan/contracts/ccjin.py::test_batches
- Legacy prove refuses implicit selection without running checks — lib/dan/contracts/ccjin.py::test_legacy_selection_required

## panes

- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/panes.py::test_start_server
- A stopped session without a launcher reports server_start — lib/dan/contracts/panes.py::test_cannot_start
- A fake session owns its layout and closes all panes in a closed workspace — lib/dan/contracts/panes.py::test_layout
- An agent's keys and prompts affect its readable screen — lib/dan/contracts/panes.py::test_agent_input
- Missing agents refuse reads and input — lib/dan/contracts/panes.py::test_missing_agent
- Distinct windows receive lines by pane id — lib/dan/contracts/panes.py::test_tmux_windows

## mailstore

- A mailbox allocates ids and keeps the visible log separate from runtime messages — lib/dan/contracts/mailstore.py::test_queue_and_log
- Delivery uses the current state and accumulates flags — lib/dan/contracts/mailstore.py::test_mark_guard
- Held messages settle or return to their own queue — lib/dan/contracts/mailstore.py::test_hold_settle_release
- Delivered messages can be dropped only while awaiting a turn — lib/dan/contracts/mailstore.py::test_drop
- Read-only mailboxes reject new mail — lib/dan/contracts/mailstore.py::test_read_only

## launchd

- A bootout that outlasts the deadline returns false while the job is still visible — lib/dan/contracts/launchd.py::test_bootout_deadline
- Plist aliases and job labels are independent — lib/dan/contracts/launchd.py::test_retire_unloaded_copies
- Loaded and running jobs have separate lifetimes — lib/dan/contracts/launchd.py::test_job_lifecycle

## net

- HTTP requests record the method, URL, body and headers — lib/dan/contracts/net.py::test_moot_post_and_get
- Unconfigured routes behave as missing resources — lib/dan/contracts/net.py::test_http_error
- Simulated delays honor the requested timeout — lib/dan/contracts/net.py::test_timeout
