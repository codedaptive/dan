## clock

- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/test_clock.py::test_session_ids
- Both clocks supply elapsed and wall readings — lib/dan/contracts/test_clock.py::test_sleep

## Tool commands

- Preserve the working directory, arguments, nonzero status and both text streams — lib/dan/contracts/test_tool_command.py::test_tool_output
- Report a missing executable as an OS error — lib/dan/contracts/test_tool_command.py::test_missing_command
- Reject an undecodable stream — lib/dan/contracts/test_tool_command.py::test_bad_text

## Index snapshots

- The snapshot fixtures exercise an in-memory image and an open WAL database — lib/dan/contracts/test_index_backup.py::test_committed_snapshot
- Missing and corrupt sources raise an OS error — lib/dan/contracts/test_index_backup.py::test_unusable_source

## files

- Nanosecond timestamp updates preserve bytes and never follow the final link — lib/dan/contracts/test_files.py::test_set_times_ns
- Normalized paths and streamed UTF-8 records retain physical line boundaries — lib/dan/contracts/test_files.py::test_resolve_and_stream_records
- Home expansion preserves shell spelling or normalizes strict paths — lib/dan/contracts/test_files.py::test_expanduser
- Writing a script retains its inode and sets permissions only when requested — lib/dan/contracts/test_files.py::test_script_write
- The link fixture creates matching relative symlinks on disk and in memory — lib/dan/contracts/test_files.py::test_script_through_link
- Scheduled handoff uses the corresponding clock — lib/dan/contracts/test_files.py::test_timed_handoff
- The link_tree fixture builds the same folders and links on disk and in memory for the resolve-through-parent rows — lib/dan/contracts/test_files_resolve.py::test_resolve_through_parent

## team

- Launch flags and exports preserve manifest precedence, ordering and the v5.5 unset — lib/dan/contracts/test_team.py::test_launch_order
- Seat reads follow team.json changes and a landing-off team's launch unsets JJ_CONFIG — lib/dan/contracts/test_team.py::test_landing_off_and_live_lanes
- A missing team.json gives the initialization diagnostic — lib/dan/contracts/test_team.py::test_missing_team_json
- Model overrides select the context window and blank flags are omitted — lib/dan/contracts/test_team.py::test_model_override_and_empty_flags
- The seat source supplies all seats separately from managed staff, launch targets, transcripts and lane paths — lib/dan/contracts/test_team.py::test_session_inputs
- Team settings retain their opening limit, trust path and installer result — lib/dan/contracts/test_team.py::test_session_machine
- Rendering writes the orchestrator role under the team home — lib/dan/contracts/test_team.py::test_session_roles
- Each session warning is delivered once with its text intact — lib/dan/contracts/test_team.py::test_session_warning

## Team memory

- The `memory_check` contract (`lib/dan/contracts/test_memory_check.py`, fixture `program/test_memory_check.py`) runs the handoff rows (own, team and none reading self and another seat, a narrowed seat reading another, a write under a read grant, an unknown target and a caller refused before its unknown target is named, agent narrower and agent wider on self and another seat, a numbered agent name and an unknown agent) against every implementation of the port. It runs against the real `verb_access` and the fake `MemoryCheckTable`.
- `seat_memory_access` answers the caller's grant for any target name (`own=False`) and never refuses a non-seat; `verb_access` does, after the grant and team checks — tests/unit/test_dan_memory_access.py

## patrol

- Lead lookup checks requests before work orders and the repository store — lib/dan/contracts/test_patrol.py::test_lead_tree_search_order
- Session evidence preserves lane state, waits, tree paths, holds, activity and branch audit groups — lib/dan/contracts/test_patrol.py::test_lane_evidence
- A lane uses only the selected transcript to classify its leads and parks a dead lead without a tree after a day — lib/dan/contracts/test_patrol.py::test_lane_states_follow_transcript
- Occupancy includes descendants and refreshes at each round boundary — lib/dan/contracts/test_patrol.py::test_occupancy_is_sampled_once_each_round

## proc

- Both process tables run literal argument and binary I/O examples — lib/dan/contracts/integration/test_proc.py::test_run

## git

- Patrol asks Git for a one-sided count and just the tip timestamp — lib/dan/contracts/test_git.py::test_patrol_history_reads
- The one-sided commit count and tip timestamp agree with the full history — lib/dan/contracts/test_git.py::test_history
- Both repositories isolate linked worktrees — lib/dan/contracts/test_git.py::test_worktrees

## wuji

- A nonempty Git index lock is preserved on refusal — lib/dan/contracts/test_wuji.py::test_nonempty_index
- Wuji contract repositories use private Git state and can simulate a concurrent origin move — lib/dan/contracts/test_wuji.py::test_origin_moved

## ccjin

- A private Jin store proves an unrecorded project at zut and rit with exit 0 and no refusal; the rit case's test sits outside the zone's paths — lib/dan/contracts/test_ccjin.py::test_unrecorded
- The program fixtures supply the real and fake Codex queue (`CodexQueueAdapter` on `FakeProc`, `FakeCodexQueue`) to the contracts suite — lib/dan/contracts/test_codex_queue.py
- The program fixtures supply `GitAdapter` and the ccwuji adapter on a missing folder to the no-folder suite — lib/dan/contracts/test_no_folder.py

## panes

- The foreground leader determines agent identity even when argv is unavailable — lib/dan/contracts/test_panes.py::test_foreground_agent
- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/test_panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/test_panes.py::test_start_server
- Herdr runs in a unique session with a disposable home when its binary and Unix sockets are available — lib/dan/contracts/test_panes.py::test_layout
- Agent input requires a detected foreground agent in that isolated session — lib/dan/contracts/test_panes.py::test_agent_input
- Tmux uses a separate socket with Terminal disabled when tmux and Unix sockets are available — lib/dan/contracts/test_panes.py::test_tmux_windows

## terminals

- A private hc and a stub core exercise the supported version floor — lib/dan/contracts/test_terminals.py::test_version_floor
- Both cores preserve run arguments and labels — lib/dan/contracts/test_terminals.py::test_run_labels
- The scripted agent reports status and turn transitions — lib/dan/contracts/test_terminals.py::test_status_events
- The scripted agent receives keys and prints its environment — lib/dan/contracts/test_terminals.py::test_send_and_keys
- Both cores distinguish timeout from completion — lib/dan/contracts/test_terminals.py::test_wait
- Both cores interrupt a working scripted agent — lib/dan/contracts/test_terminals.py::test_interrupt
- Both cores expose exit, kill, removal and unknown machine outcomes — lib/dan/contracts/test_terminals.py::test_exit_kill_rm
- The fake and a private hc with a kept terminal produce signaled loss — lib/dan/contracts/test_terminals.py::test_lost
- The fake and a private hc stopped then started again (`hc_stop` gives stop and start) under a private session named by argument and scratch XDG folders end every open event stream and give out no earlier address — lib/dan/contracts/test_terminals.py::test_address_not_reused
- The scratch hc core's socket is found through hc_socket_path from the session the opener is given, the same resolver the program uses — lib/dan/contracts/integration/test_terminals.py::test_open_terminals

## mailstore

- Only queued legacy broadcasts acquire the no-wake flag — lib/dan/contracts/test_mailstore.py::test_migrate_broadcast
- The mailbox uses a temporary SQLite file or isolated in-memory rows — lib/dan/contracts/test_mailstore.py::test_queue_and_log

## launchd

- A failed bootstrap retries once and reports the final diagnostic — lib/dan/contracts/test_launchd.py::test_bootstrap_retry
- A bootout that outlasts the deadline returns false while the job is still visible — lib/dan/contracts/test_launchd.py::test_bootout_deadline
- Real service tests require launchctl and a GUI domain, with an independent bootstrap probe for installation cases — lib/dan/contracts/test_launchd.py::test_job_lifecycle

## net

- The HTTP fixture serves only loopback and skips real exchanges when listener creation is denied — lib/dan/contracts/test_net.py::test_moot_post_and_get

## Landing docs

- The landing_docs fixture runs the LandingDocs contract on the in-memory MemoryLandingDocs — lib/dan/contracts/test_landing_docs.py::test_note_docs_land

## Zone rules

- Jobs in a common package take turns on disk and in memory — lib/dan/contracts/test_zone.py::test_queue_packages
- Hang decisions, build times and test counts use supplied samples and output — lib/dan/contracts/test_zone.py::test_watch_and_counts
- Group selection starts the checkout’s pytest entry and keeps the project import path — lib/dan/contracts/test_zone.py::test_kind_entry
