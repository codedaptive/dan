# Handoff: codeteam v2 (on herdr), 2026-10-24 05:15 CDT

Read this first when resuming the v2 project. The v1 project has its own handoff:
`scratchpad/HANDOFF-CODETEAM-V1-2026-10-24.md`.

## What v2 is, in one paragraph

codeteam v2 replaces codeteam's **runtime** with herdr (https://herdr.dev, Rust, v0.9.5,
`brew install herdr`) and keeps codeteam's **process** by loading v1 (`bin/codeteam`) as a library.
The runtime covers windows, launching sessions, delivering messages, knowing who is working or
stuck, the lane cap and swap, and driving compaction. The process covers the manifest, worktrees,
roles, the zone guard, unit/squash/push-up/integrate/promote, sweep, the branch rule and test
records. Messages live in a store shaped like QueueKit, so moot can become the messaging layer
(QueueKit items delivered by MCP push) once moot supports push. That is planned for "the coming
weeks" and is on moot's ledger of planned work through Designer-Moot. The long-term plan (Bob): the
forge team, still on v1, studies v2 and works out how forge absorbs it. Forge's own canon already
names the three planes: framework = codeteam's process, dispatch = herdr, intelligence = moot
(GeniusLocus).

## Status at handoff

- **Built overnight** (03:20 to 05:00) while Bob slept, on his instruction: "make your best guess,
  record what you chose and didn't choose."
- **Bob has NOT reviewed it yet.** The review starts with `v2/MORNING.md`, then `v2/RESULTS.md`,
  `v2/DECISIONS.md`, `v2/README.md`.
- **Everything is committed** in the codeteam repo (`~/devlop/codeteam`); the latest is 8c01e8b.
- **Proven:**
  - 3 smoke tasks.
  - A read-only test baseline on a copy of fulcrum.
  - Two repeatable from-scratch runs that pass without help: lab flow 237 s / 241 s, and the factory
    flow (exchange, Kong, integrate with three READYs, Nagatha promote) 457 s.
  - Driven compaction, the blocked alert, and a herdr server restart with resume.
- **Running now** (herdr session `codeteam`, two workspaces):
  - `smoke` (w3): Orc-Smoke, alpha, beta, and the loop in pane w3:p2.
  - `fulcrumcopy` (w4): Orc-Fulcrumcopy, MindKit, SpineKit, FulcrumAI, and the loop in pane w4:p2.
  - The sessions are idle. Leave them for Bob to look at, or end them with
    `codeteam2 down <manifest> [--close]`.
- **herdr server:** started with `nohup herdr server --session codeteam`; its log is in
  `v2/logs/herdr-server.log`. `codeteam2 up` restarts it if needed.

## Where things are

| What | Where |
|---|---|
| Code | `~/devlop/codeteam/v2/codeteam2/`: `herdr.py` (CLI client), `store.py` (SQLite, QueueKit-shaped), `transport.py` (herdr prompt now, `MootPushTransport` stub), `team.py` (v1 as a library, sessions, launch scripts, role rendering and rewrites, folder approval, the exchange graft graph, the channel-log mirror), `scheduler.py` (layout, `plan()` pure rules, the loop, the v1-inbox bridge, sidebar metadata), `cli.py` |
| Entry point | `~/devlop/codeteam/v2/bin/codeteam2` |
| Tests | `cd ~/devlop/codeteam/v2 && /opt/homebrew/bin/python3 -m unittest tests.test_v2` (14 tests: plan rules, store, role-rewrite regexes against v1's templates) |
| Smoke runner | `python3 v2/smoke/run.py --name <x> [--factory] [--keep] [--timeout N]` (sandbox only; refuses the names smoke and fulcrumcopy) |
| v2 team manifests | `~/devlop/codeteam/v2/teams/`: `smoke.toml`, `fulcrum-copy.toml`, plus the runner's (smokerun, smokefab, smokefab2). They are NOT in `teams/`, so v1's cron never touches them |
| Smoke team's `.claude` | `v2/smoke/claude/` (zone-guard hooks, `smoke.md` rule, compaction commands); `v2/smoke/claude-fab/` adds the Kong and Nagatha catalog agents |
| Sandbox | `~/devlop/sandbox/`: `smoke-project` + `smoke-origin.git` + `team-smoke`; `fulcrum-copy` (cloned from ~/devlop/fulcrum at bbac6eed4, origin = local bare `fulcrum-copy-origin.git`) + `team-fulcrumcopy`; the runner's projects and teams; `moot-pin` link |
| Per-team v2 state | `<team>/team/v2/`: `messages.db`, `messages.log`, `state.json`, `codeteam2.log`, `heartbeat`, `run.lock`, `launch/<session>.sh` |
| Tracker and plan | `~/devlop/codeteam/scratchpad/CODETEAM-V2.md` (phases 1-7 done, 8 = hand to forge) |
| Docs for Bob | `v2/MORNING.md`, `v2/RESULTS.md` (15 findings), `v2/DECISIONS.md` (24 decisions with alternatives), `v2/README.md` |

## How it works (enough to change it safely)

- **Layout:** one herdr session `codeteam` for all v2 teams, and one workspace per team, labelled with
  the product. The `staff` tab holds the orchestrator, assistants and the `<product>-codeteam2` loop
  pane; each lane has its own tab. Each pane's label is the herdr agent name `<product>-<session>`
  (`[a-z][a-z0-9_-]{0,31}`). The sidebar shows the session's display name and a `mail` token.
- **Launch:** `team.write_launch_script` writes `<team>/team/v2/launch/<key>.sh`. It contains v1's
  flags (claude-home launcher, --settings, --append-system-prompt-file, --add-dir, --session-id or
  --resume) and v1's env, plus `CODETEAM_RUNTIME=herdr`, `CODETEAM_BIN=<codeteam2>` and
  `HERDR_AGENT=claude`. The loop runs `bash <script>` in the pane with `herdr pane run`; herdr detects
  Claude and the loop renames the agent. `[v2] agent = ""` drops `--agent` for lanes and the
  orchestrator only; assistants keep theirs.
- **Runtime verbs in role files:** say, watch, await, launch, sleep, status, nudge and compact-now point
  at codeteam2 (by monkeypatching v1's `t.cmd`). Process verbs stay v1's.
- **The loop** (`codeteam2 run`, 2 s poll) follows the rules in `plan()`:
  - Deliver only when the session is idle or done, one message per turn.
  - Never deliver before the session's first turn has been seen (a startup race lost prompts).
  - A turn is proven when herdr's `state_change_seq` moves. A prompt that starts no turn within 25 s
    is put back, up to 3 tries, then held with a NOTE to the orchestrator.
  - Staff with mail start without a cap. Lanes start by oldest mail within the cap.
  - At the cap, a lane idle for `swap_idle_min` with nothing waiting gets /exit. Lanes over the cap
    and idle get /exit too.
  - After its own /exit, the loop answers exactly Claude's "Background work is running → Exit and stop
    tasks" dialog and nothing else.
  - A session blocked longer than `blocked_alert_min` produces one NOTE to the orchestrator and a herdr
    notification.
- **Messages:**
  - `codeteam2 say` keeps v1's signature. A `TO` list (`Nagatha,Kong`) becomes one message per session.
  - A message to Bob, user or human gets the target `user`: stored, shown in status, and raised as a
    herdr notification.
  - Every message is also mirrored to v1's channel log, as exactly v1's line, because v1 parses READY
    lines.
- **`watch` never shows message text.** It only says mail is waiting. Messages reach a session ONLY as
  `[codeteam]` prompts, because a lane rightly refused a request it read in tool output (prompt
  injection caution). This is the key design finding, and an argument for moot push.
- **The v1-inbox bridge:** v1 process commands still post into `ledger/inbox/*.json`. The loop moves
  them into the store each tick and the files into `inbox/read/`. A `to all` note goes to the
  orchestrator normally. Other sessions get it only while awake (note `broadcast`), and it never wakes
  them. Missing this caused a promote deadlock.
- **Role rewrites:** after v1 renders a v2 team's role files, v2 rewrites the watcher sentence, the
  orchestrator's "watch --now is your view" line, and "read messages from the --now output". A test
  fails if v1's templates change those sentences.
- **`up`:**
  - Approves each session folder in `~/.claude.json` for trust and for external `.claude` imports (the
    imports dialog blocked the first start).
  - For factory teams, builds exchange's graft graph (Kong refuses to review without it), excluded
    through `info/exclude`.
  - Starts staff (`--resume` resumes by stored sid) and restarts a dead loop (checked through the
    `run.lock` flock, not the heartbeat).
- **Shared-file change:** `share/claude-hooks/zone-guard.py` calls `$CODETEAM_BIN` for say and
  compact-now, falling back to v1's codeteam. 37 guard tests and 145 v1 tests passed after it.

## Decisions to have Bob confirm (marked REVIEW in DECISIONS.md)

1. v2 replaces only the runtime and keeps v1's process (no rewrite).
2. herdr's Claude integration is NOT installed: it edits the global `~/.claude/settings.json`, which
   v1 sessions would load. v2 resumes sessions itself by stored session id.
3. The interim message store is SQLite shaped like QueueKit, behind `store.py`/`transport.py`, until
   moot push.
4. Also decided overnight, without asking: Python; it lives inside the codeteam repo; one herdr
   session for all teams; poll instead of events; fresh starts by default (resume optional); lab mode
   with 3 lanes for the fulcrum copy.

## Known gaps and next steps (none started)

1. **v2 role templates.** The channel-reading steps in v1's templates still cause the odd duplicate
   reply (2 of 61 left in the last factory run). Today's rewrites are text substitutions.
2. **Moot push transport.** Implement `MootPushTransport` once moot's MCP server supports push.
3. **Events** (`events.subscribe`, `pane.agent_status_changed`) instead of 2 s polling; handle
   `events_lost` with a snapshot.
4. **Phase 8:** hand v2 to the forge team. Designer-Forge studies it and writes how forge absorbs it.
5. **Moving a real team to v2:** aimodel or bench first, between missions, never moot mid-mission.
   That needs a `[v2]` table in its manifest, the manifest moved out of v1's cron (or v1 cron skipping
   v2 teams), and `codeteam2 up`.
6. **`mcp = false` does not keep smoke sessions out of moot's memory estate**: the mootx01 plugin is
   global. They filed some smoke-titled memories. Disable the plugin per team if that matters.
7. **The fulcrum copy's 3 SpineKit failures** may be the MOOT pin chosen by date (53c62ab074).
8. **herdr's detection manifests update from herdr.dev by default** (`[update] manifest_check = false`
   to pin them).

## Gotchas learned

- Restart the loop after code changes: `herdr pane send-keys <loop pane> ctrl+c`, then
  `herdr pane run <pane> "<codeteam2> run <manifest>"`. Long-running `codeteam2 watch` processes keep
  old code; `pkill -f "codeteam2 watch"`.
- Use `HERDR_SESSION=codeteam` for every herdr CLI call.
- The tool shell caps a call at about 60 s; run long things in the background and poll in steps of
  50 s or less.
- BSD sed has no `\b`; use python for regex edits.
- `git diff` has no `--pathspec-from-file`.
- A pathspec commit (`git commit -- <paths>`) commits the working-tree state of those paths, not the
  index (this bit once when untracking `.claude` in fulcrum).
- A TOML top-level key after a `[[table]]` belongs to that table. Put assistants' tables last.
- The smoke runner's DONE check must match the orchestrator as sender (Kong's answer to Bob once
  passed for it).

## Working with Bob (applies here)

- Keep messages short and plain.
- Ask one question at a time, with 2-3 sentences of context.
- Don't bolt into action on big changes.
- Don't guess about systems you haven't examined.
- Never touch the real fulcrum; use the copy or the smoke project.
- Record every choice made without him, with the alternatives you didn't take.
