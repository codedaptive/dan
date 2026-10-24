# codeteam v2: codeteam's runtime on herdr

Built 2026-10-24 overnight. Plan and tracker: `../scratchpad/CODETEAM-V2.md`. Every choice made
without you, with what was not chosen: `DECISIONS.md`. What ran and what it showed: `RESULTS.md`.

## What it is

codeteam v1 does two jobs: the **process** (manifest, worktrees, roles, the zone guard, the git flow,
test records, the branch rule) and the **runtime** (windows, launching sessions, delivering messages,
guessing who is working or stuck, the lane cap, driving compaction). v2 keeps the process (it loads v1
as a library) and replaces the runtime with herdr:

| Runtime job | v1 | v2 |
|---|---|---|
| Windows | tmux groups, Terminal tabs | one herdr session `codeteam`: a workspace per team, a `staff` tab, a tab per lane |
| Starting a session | launch script + PID registry | the same launch script, run in the session's pane; herdr detects Claude and v2 names it `<team>-<session>` |
| Who is working or stuck | transcript age, PIDs, guesses | herdr's state per pane: working, blocked, done, idle |
| Delivering a message | channel files + a watcher typing into the session | a message store (QueueKit-shaped; moot push later); delivered with herdr `agent prompt` only when the recipient is idle or done, never into a dialog |
| Lane cap and swap | cron `wake` on guessed idleness | the loop, on real state: wake for mail within the cap; at the cap, /exit a lane idle for `swap_idle_min` with nothing waiting |
| Stuck agents | patrol, after the fact | blocked longer than `blocked_alert_min`: a NOTE to the orchestrator and a herdr notification, once |
| Compaction | `codeteam compact-now` typing /compact | the hook queues `/compact` and the resume line; the loop types each when idle |

## Use

```bash
V2=~/devlop/codeteam/v2
$V2/bin/codeteam2 up <manifest>          # workspace, roles, staff sessions, and the loop in its own pane
$V2/bin/codeteam2 status <manifest>      # every session's real state and its mail
$V2/bin/codeteam2 say <manifest> general Bob REQUEST Orc-<Team> "..."   # talk to the team
$V2/bin/codeteam2 tail <manifest>        # follow the team's messages live
herdr session attach codeteam            # watch it all live (ctrl+b q detaches; everything keeps running);
                                         # the sidebar names each pane (Coord-alpha) with its waiting mail
$V2/bin/codeteam2 down <manifest> [--close]
```

A team needs a `[v2]` table in its manifest (all optional): `herdr_session`, `cap`, `swap_idle_min`,
`blocked_alert_min`, `poll_s`, `lane_model`, `staff_model`, `agent` (empty: no --agent), `mcp`,
`resume`. The smoke team, `teams/smoke.toml`, shows them all.

Process commands stay v1's: `codeteam unit|squash|push-up|integrate|promote|approve|sweep ... <manifest>`.

## Files

- `codeteam2/herdr.py`: herdr CLI client.
- `codeteam2/store.py`: the message store (SQLite now, moot later; one interface).
- `codeteam2/team.py`: the team (v1 loaded as a library), sessions, launch scripts, role rendering
  with the runtime verbs pointed at codeteam2.
- `codeteam2/scheduler.py`: layout in herdr, and the loop (`plan()` holds its rules as a pure function).
- `codeteam2/cli.py`: the commands.
- `tests/test_v2.py`: the loop's rules and the store, without herdr.
- `teams/smoke.toml`, `smoke/claude/`: the smoke team (sandbox only).
- `smoke/run.py`: a repeatable smoke run (fresh project and team, one task, checked end to end).
- `codeteam2/transport.py`: how a message reaches a session (herdr prompt now; moot push planned).
