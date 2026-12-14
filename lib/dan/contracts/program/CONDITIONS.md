## clock

- Fresh session IDs are distinct version 4 UUIDs — lib/dan/contracts/clock.py::test_session_ids
- Both clocks supply elapsed and wall readings — lib/dan/contracts/clock.py::test_sleep

## files

- Home expansion preserves shell spelling or normalizes strict paths — lib/dan/contracts/files.py::test_expanduser
- Writing a script retains its inode and sets permissions only when requested — lib/dan/contracts/files.py::test_script_write
- The link fixture creates matching relative symlinks on disk and in memory — lib/dan/contracts/files.py::test_script_through_link
- Scheduled handoff uses the corresponding clock — lib/dan/contracts/files.py::test_timed_handoff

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

- Both process tables run literal argument and binary I/O examples — lib/dan/contracts/proc.py::test_run

## git

- Both repositories isolate linked worktrees — lib/dan/contracts/git.py::test_worktrees

## wuji

- Wuji contract repositories use private Git state and can simulate a concurrent origin move — lib/dan/contracts/wuji.py::test_origin_moved

## ccjin

- Private Jin stores separate recording from read-only proof queries — lib/dan/contracts/ccjin.py::test_unrecorded
- Jin 2 reports work remaining, then reuses completed tests on the next batch — lib/dan/contracts/ccjin.py::test_batches
- Legacy prove refuses implicit selection without running checks — lib/dan/contracts/ccjin.py::test_legacy_selection_required

## panes

- Live window listings preserve pipes in names and exclude dead panes — lib/dan/contracts/panes.py::test_live_tabs
- A cold session starts once under its own launchd label — lib/dan/contracts/panes.py::test_start_server
- Herdr runs in a unique session with a disposable home when its binary and Unix sockets are available — lib/dan/contracts/panes.py::test_layout
- Agent input requires a detected foreground agent in that isolated session — lib/dan/contracts/panes.py::test_agent_input
- Tmux uses a separate socket with Terminal disabled when tmux and Unix sockets are available — lib/dan/contracts/panes.py::test_tmux_windows

## mailstore

- The mailbox uses a temporary SQLite file or isolated in-memory rows — lib/dan/contracts/mailstore.py::test_queue_and_log

## launchd

- A bootout that outlasts the deadline returns false while the job is still visible — lib/dan/contracts/launchd.py::test_bootout_deadline
- Real service tests require launchctl and a GUI domain, with an independent bootstrap probe for installation cases — lib/dan/contracts/launchd.py::test_job_lifecycle

## net

- The HTTP fixture serves only loopback and skips real exchanges when listener creation is denied — lib/dan/contracts/net.py::test_moot_post_and_get
