# codeteam v2: codeteam's runtime on herdr

Proof built 2026-10-24 overnight; finished 2026-10-25/26 (plugin, delivery rules, recovery, the
production list). Every choice made without you, with what was not chosen: `DECISIONS.md`. What ran
and what it showed: `RESULTS.md`.

## What it is

codeteam v1 does two jobs: the **process** (manifest, worktrees, roles, the zone guard, the git flow,
test records, the branch rule) and the **runtime** (windows, launching sessions, delivering messages,
guessing who is working or stuck, the lane cap, driving compaction). v2 keeps the process (it loads v1
as a library) and replaces the runtime with herdr:

| Runtime job | v1 | v2 |
|---|---|---|
| Windows | tmux groups, Terminal tabs | one herdr session `codeteam`: each team has one workspace with an Orc tab (orchestrator, Backporter), a Leads tab (director, designer), a Staff tab, a tab per lane (named by the lane key), and a Team tab for the loop's own terminal. A terminal's tab label is `<team>.<tab>`, where `<team>` is the product. `up` and a seat's start or restart name the team's space after the product and each tab in use (id `<team>.<tab>`, name `<tab>`) through the herdr app; the loop's tick keeps naming any the app has not yet taken in, up to a deadline |
| Starting a session | launch script + PID registry | the same launch script, started in an hc terminal; the start writes the seat's run record (its hc address, with no end carried over from an earlier run) before it returns. A seat whose recorded run is still live is not started again, and a start is refused when no terminals port is available. The team terminals use the `dan-<product>` hc session, not ambient `HC_SESSION`. A stop sends `/exit` to the recorded address and returns without waiting. A seat the loop stopped has its terminal removed once it finishes; a seat that exits on its own keeps its terminal. A terminal carrying a seat's labels at another address is reported once, as a log line and a NOTE to the orchestrator, and never touched |
| Who is working or stuck | transcript age, PIDs, guesses | one hc event stream per team: a seat's state is its recorded run's, and the run is marked ended when the stream reports it finished, lost or missed, or, at the loop's first tick, when it is no longer live. A seat with no live recorded run is absent. A seat whose turn ended on an error shows as `error` in `status` and the loop's records; it takes mail, counts as quiet, and can be slept, swapped, idle-exited, refreshed and restarted as an idle seat can. A start whose first prompt carries the seat's due timed wake files no second wake in that tick; the next wake is due one period after the start. `status`, `up`, `down`, `launch` and `sleep` list the team's terminals once and never wait on an exit |
| Delivering a message | channel files + a watcher the session runs and re-arms every turn | a message store (QueueKit-shaped; moot push later); mail goes only to the seat's live recorded hc address, when it is idle, done or in error, or for a first delivery when its own turn has ended but background leads keep it working; not into a dialog, permission prompt or subagent view. A seat without a live recorded address gets no loop send; the companion tools retain a draft hold for herdr-pane seats. The loop walks a subagent view back to main through its agent list, one key a tick; after 8 keys in one view episode it stops and raises the hold once. Queued mail goes in one prompt; after three prompts with no turn the orchestrator gets one NOTE and Bob one notification (none again for mail already named), and the recipient's mail waits until its state changes. A session started for mail gets it in its first prompt. Slash commands count as delivered when send returns, whether or not a turn started, and are not redelivered. |
| Lane cap and swap | cron `wake` on guessed idleness | the loop, on real state: wake for mail within the cap; at the cap, /exit a lane idle for `swap_idle_min` with nothing waiting (mail waiting behind a no-turn episode does not count; DECISIONS 106), passing over a lane Bob put on hold (`team/held/<key>`) or one whose pane shows a subagent's view or a permission prompt (it keeps its slot; the next idle lane goes) |
| Idle sessions | tick: /compact at 3 h, /exit at 6 h | /exit after `idle_exit_h` (1) with nothing waiting (mail waiting behind a no-turn episode does not count), never the orchestrator or a designer, nor a session Bob put on hold (`team/held/<key>`) or one whose pane shows a subagent's view or a permission prompt, nor one with background work running (no /exit is sent; its hold is BG_HOLD_S, 10 min); a session idle 50-58 min with at least 150k tokens of context and nothing waiting gets /refocus, /prepare-for-compact, /compact and /recover-from-compact while its cache is warm (DECISIONS 274), sent only when each has a command file the session can see (`.claude/commands/<name>.md` or `.claude/skills/<name>/SKILL.md` under its cwd or `~/.claude`; /compact is built in), otherwise none is sent and the missing names are logged; below that, Claude Code's own idle compaction at 55 min; a lane ended for idleness gets `make zone-clean` in its zone folder (under branch flow v5.5 `zwt/<lane>`, else its standing worktree) once it has exited, skipped when the folder is not its own work tree top (printing one line and recording nothing) or a process is working in it; with `idle_mode = "clear"` the refresh is replaced: a session idle `refresh_idle_min` (for one in `keep_awake`, since its last line not from codeteam), or idle at all once its context reaches the hook's 70% point (`CT_CTX_PREPARE` of `CODETEAM_CTX_WINDOW`), with at least 50k tokens and no background work gets /refocus and `/start-clean <key>`. If team memory returns a handoff for that seat written at or after the moment the clear began, to the second, the loop sends /clear and `/seat-resume <key>` (staff) or an idle /exit, with `/seat-resume <key>` at the next start (lanes). If team memory does not answer before the clear or returns no such handoff afterwards, the loop compacts instead and logs the reason; a command the clear types (/refocus, /start-clean, /seat-resume) with no file the session can see starts no clear: staff gets the refresh instead (queued only when its own commands have files), a lane is left to the idle exit, logged once (DECISIONS 5551-5554) |
| Permission prompt | not handled | a session at that question for 2 min (from when the loop first saw it) gets its No row's digit (never Yes, and Enter only when the ❯ stands on that row); its mail waits meanwhile; the session gets a line naming the rule, and the orchestrator a NOTE naming the session and the command, on each No confirmed in that same tick (the read right after the digit shows the question gone, or the ❯ on that row and Enter sent), and a question still shown 2 min after a confirmed No gets the No again; any other outcome (the ❯ on another row, a failed send, read or Enter) mails nothing and is tried again after another 2 min while the question stands, and a later read with no question after such a No logs that how it was answered is unknown and mails nothing; the digit and the Enter each pass the identity check first, with no exception for sessions from before identities were recorded, and a refused digit sends no key and no mail and is checked again after another 2 min (SPEC-permission-prompt-2026-11-30, point 6); `codeteam2 status` shows how long since the loop first saw the question, through any No |
| Stuck agents | patrol, after the fact | blocked longer than `blocked_alert_min`: a NOTE to the orchestrator and a herdr notification, once, naming the kind (permission, question or auth). A turn that ends in error at the seat's recorded address is an API error when the transcript's last answer is Claude Code's API-error record; the status message before that record is the line shown and reported. It is reported once (log, herdr notice, a NOTE to the orchestrator unless it is the orchestrator); once a seat of the same model family has finished a turn since, the session gets the resume line once, with no Esc; if the resumed turn ends on an error again, the orchestrator gets one NOTE that the resume did not take (none if it is the orchestrator). A helper agent that has waited on an API request for over 15 minutes, with a same-family turn finished since, is named in one NOTE to its session, with the session's own helper it runs under. A helper is sorted from its own records into handed back, retry wait, blocked, dead or quiet; only a record of its end makes it dead (Claude Code's interrupt entry, its session's TaskStop, `finished: true` without a hand-back, or its session ended or replaced), and a dead helper is named in one NOTE to its session within 5 minutes; none goes for one the session stopped itself or named in its first prompt after a restart (SPEC-api-retry-wait-2026-12-02) |
| Patrol (idle/asleep lanes with work, absent lanes with mail waiting, requests not taken up, dead leads, SERIAL (a lane with queued requests and fewer running leads than queued is told to start a lead for each, even on the same files), branches, stalled waits) | cron every 30 min, a REQUEST that wakes the orchestrator | v1's same checks from the loop every `patrol_min`, plus v2's own STALLED WAIT (a work order others wait for, with no lead at work and no commit for 4 h; a lead is at work when its own records, read from the lane session's helpers, show it blocked, in the retry wait or quiet, whoever is inside its tree, and only when no lead is found is it someone inside the tree) and ABSENT WITH MAIL (an absent lane whose oldest waiting mail, not ride-along or no-wake (a broadcast, or `say --no-wake`), has waited over the idle threshold) and NOT TAKEN UP (a REQUEST delivered over the idle threshold and under a day ago to an idle or absent lane with no ledger row, no work-order tree, no later message from the lane, no later orchestrator message naming it, and no landing (`Zone: <lane>`) or publish (`land <change> (<lane>)` or `land <change> (<lane>/rwt-<request>)`) commit since on the base branch or on integration); findings ride along with the orchestrator's next prompt and show on the board; only the kinds in `patrol.WAKES` (stalled work orders and waits, idle or asleep lanes with work, absent lanes with mail waiting, requests not taken up, dead leads, a team idle with work, held squashes) wake it. The lead check judges the lead of every ledger row past queued with a tree or an `agent-<id>` token by its own records (the coordinator's helper that token names, or whose first prompt, a later prompt or a SendMessage resume names the work-order folder at a name boundary (a longer folder name that starts with it does not count); the most recently written wins), never by a quiet folder or the processes in it; a row whose stage starts with a wait word (blocked, waits, waiting, held, handed, accepted) is skipped on every team: never judged, never a running lead (its work order neither), never parked; v1 also skips a row naming an awaited feature and, on a landing team, a landing hold: `DEAD LEAD` only when they show it ended (interrupt entry, TaskStop, closed without a hand-back, its session ended or replaced); otherwise `BLOCKED LEAD` (what it waits on, since when), `LEAD IN RETRY WAIT` (since when), `QUIET LEAD` (its last entry and when), `HANDED BACK LEAD`, or `LEAD NOT FOUND` when no helper of the lane's current session is named by its `agent-` token or names its folder; only DEAD LEAD wakes the orchestrator, the others ride along. A blocked, retry-wait or quiet lead counts as a running lead for IDLE WITH WORK and SERIAL and not as parked, as does an open work order whose lead is at work (by its own records; by its tree only when no lead is found); a dead or handed-back lead never does. Once a day patrol writes `reports/layout-drift.md` in the orchestrator's ledger. It lists files outside `layout.toml` (tracked on the base branch or untracked in each `zwt/<lane>` worktree), or says `no layout declared` if the file is missing. Only findings, including a missing layout, get a ride-along NOTE. |
| Rate limits | typed resume lines after a backoff | Claude Code's own unattended retry mode (`CLAUDE_CODE_RETRY_WATCHDOG`) stays on. A session whose terminal, read at its recorded address, shows its `retrying in … · attempt n/m` line just above the input box is in an episode: `codeteam2 status` shows `API ERROR: <line>` and the deck its api error flag. Once the line has stood 5 min and a seat of the same model family, on any team on the machine, has finished a turn since the episode began, the loop ends the wait with one interrupt to the recorded address. It types the resume line once, when the seat reports idle; while the line still stands, the interrupt is tried again after another 5 min. A run that ends during the episode ends the episode with nothing typed. The orchestrator gets one NOTE per episode, none about itself. The machine-wide record of finished turns is `~/.local/state/codeteam2/model-turns.json` (model family to the epoch of the last finished turn by any seat; every team's loop merges into it under an flock on `model-turns.json.lock`, writing a temp file then replacing; `CODETEAM_MODEL_TURNS` overrides the path) (SPEC-api-retry-wait-2026-12-02) |
| Crash and reboot | cron, PID registry | `ccdan init` writes two per-team launchd agents: at login one runs `codeteam2 up <manifest> --resume --if-was-up`, bringing back the core, standing seats resumed, and loop if the team was up and is neither down nor halted; the other runs `codeteam2 ensure-loop <manifest>` every minute, ensuring the core and loop under the same conditions without starting seats. The agents take effect at the next login |
| Compaction | `codeteam compact-now` typing /compact | the context warning and `compact-now` both put `/compact` ahead of mail at the next turn end, even with background work. The loop sends the resume line after compaction and releases mail after the resume turn |

`codeteam-type-all` and `codeteam-continue` read and send to a live recorded seat through the terminals port at its recorded address. Seats in `idle`, `done` or `error` can receive input. A seat without a run record keeps the herdr path and its identity and draft checks; hc sends do not use the draft hold. For an exit dialog, `codeteam-type-all` interrupts a recorded terminal at its address. A seat that refuses a type-all send is listed once and not retried in that run; a real run with an unreached seat exits 1.

Stop, down, sleep and halt act on a recorded terminal only when it is live and its labels identify the team and seat. A gone or finished terminal is not running and is not named as an unknown owner. Halt leaves a live foreign-labelled terminal alone, reports it as an unknown owner if it remains, and exits 1.

`restart-when-safe` stamps the first mark time. If a marked seat has not restarted safely, the loop requests its stop at the first turn end at least an hour after the mark, even with queued mail or background work. A seat on hold or already stopping is not restarted; deliveries removed for the restart are redelivered if the stop is refused.

Patrol also reports a landing queue refusal, requests rebased at least three times, running leads over four hours old, and work orders held on purpose. The held-work line is reported at most once a day. Waiting-review reminders are not part of this change.

For Claude's background-work exit dialog, a forced stop chooses “Exit and stop tasks”; other stops choose “Stay”. After the digit, Enter or Esc is sent only if the dialog is still shown: Enter when the chosen row is selected, otherwise Esc. In the observed Claude Code 2.1.328 halt, the digit alone confirmed the choice.

When `codeteam-continue` discovers teams and checks a managed session's owner, it uses the manifest's product as the team name; a missing, empty or non-string product falls back to the resolved manifest's filename stem. For discovery, `worktree_root` is used when present, including an empty value; when absent it defaults to `~/devlop/team-<stem>`, using that resolved manifest stem, with the team folder under it.

On initialization, Dan regenerates the orchestrator's, managed assistants' and lanes' launch scripts from the current team settings and session IDs. It writes each script atomically and reports the path; a refused model produces a warning and leaves that seat's script unchanged while initialization continues. External assistants' scripts are not regenerated. For a new landing team without a docs assistant, initialization adds one unless the freshly read manifest is invalid TOML or its `seats` value is not a table; in either case it silently leaves the manifest and assistants unchanged.

`codeteam-check-team` starts on platforms without `os.getuid`. When no UID is available, it skips the launchd runner checks without calling `launchctl` and reports them as INFO rather than PASS.

`codeteam plan-check` checks the paths changed by the request's own saved commits, identified by the `Wuji-Request: rwt-<request>` trailer, against its plan and zone walls. It considers commits reachable from HEAD but not from the zone branch or the recorded cut base, and includes both paths of a rename. Other commits and working-copy changes are not checked. If there are candidate commits but none belongs to the request, it lists their abbreviated IDs and exits 2 without checking; if there are no candidate commits, there are no changed paths to check. A git history error is printed and exits 2. Every own commit's paths are judged, even if a later commit removes the change.

`dan.program.zone` can be imported on Python platforms without the `resource` module, including Windows; child resource usage loads that module only when read. `zone_ports()` uses a `None` UID where `os.getuid` is unavailable and returns a `None` load sample where `os.getloadavg` is unavailable. The shared `LocalFiles` adapter imports without `fcntl` and selects a Windows `msvcrt` lock when `fcntl` is unavailable. These changes alone do not establish complete Windows support for zone commands.

Session environment preparation leaves `PATH` unchanged on Windows; on other platforms it prepends the standard macOS and system paths only if that exact prefix is not already present. On Windows it preserves a `GIT_SSH_COMMAND` containing both `BatchMode=yes` and `ConnectTimeout`, or replaces it with a noninteractive SSH command without the Unix `timeout` wrapper. The runtime constructs its launchd port on first use. These changes do not establish Windows support for every command or seat environment.

The shared promotion-policy client is available to Dan through `PromotionPolicy.evaluate`: the `Ccwko` adapter calls `ccwko evaluate --json` with the policy, results and any per-requirement revisions. A refused or unreadable response raises `PolicyFault` rather than returning an evaluation. The shared policy builder requires approval for land and one of the publish-evidence alternatives for publish, including for an unexpected parent through its defaults; approval reporters are `kong` and `codeteam-land`. This describes the shared client and policy, not an assertion that every landing path uses them. Binary lookup prefers an existing absolute `~/.local/bin/ccwko` or `ccwuji` and otherwise uses the bare name on PATH where the caller supplies an existence check.

The shared team-memory `decide` and `set_milestone_status` interfaces return a list of outcomes for old facts whose retirement failed after the replacement was filed. The moot adapter reads each failed retirement back as `settled`, `still active` or `unknown`; when a retirement got no network answer and the old fact remains active, it retries once. The files adapter returns an empty list. Separately, seat-name lookup rejects a non-table `seats` value with a `ValueError` naming `[seats]`.

## Running a team on v2 (runbook)

```bash
V2=~/devlop/team-dan/design/dan/v2
# 1. Give the manifest a [v2] table (herdr_session = "codeteam" is enough), then:
$V2/bin/codeteam2 up teams/<team>.toml --loop-only   # the loop only; sessions start when mail comes
#    or: $V2/bin/codeteam2 up teams/<team>.toml       # and start the staff now, one at a time
# 2. Init writes a login launchd agent for up --resume --if-was-up and a minute agent for
#    ensure-loop. They take effect at the next login; ensure-loop starts no seat.
#    While team/v2/up exists, v1's cron wake stands aside; wake --plan names the minute
#    launchd agent. Tick and patrol skip the team, and sweep and rotate still run.
# 3. After a reboot, `up --if-was-up --resume` brings the team back with its staff resumed, when it
#    was up and is neither down nor halted.
# 4. Back to v1:
$V2/bin/codeteam2 down teams/<team>.toml             # ends the sessions; v1's cron takes over again
```

A live `codeteam teardown` unloads the team's `com.codeteam.dan.<manifest-stem>.login` and
`com.codeteam.dan.<manifest-stem>.minute` launchd agents before removing their plists. If an agent remains loaded,
it prints `<label>: still loaded`. With `--dry-run`, teardown unloads nothing.

What is safe and what is not, with herdr itself: see "Use" below and `herdr session attach codeteam`.
Never `herdr server stop` the `codeteam` session by hand unless you mean to stop every team using it.

## Use

```bash
V2=~/devlop/team-dan/design/dan/v2
$V2/bin/codeteam2 up <manifest>          # workspace, roles, staff sessions, and the loop in its own pane;
                                         # each staff start waits until the one before shows its first turn,
                                         # 30 s (START_STAGGER_S) at most
$V2/bin/codeteam2 status <manifest>      # every session's real state and its mail
$V2/bin/codeteam2 lists <manifest> [--milestones]   # the task lists' exception lines (nothing when none);
                                         # --milestones adds one summary line per milestone
$V2/bin/codeteam2 say <manifest> general Bob REQUEST Orc-<Team> "..."   # talk to the team
                                         # (in a session FROM must be that session, or codeteam;
                                         #  else an unknown CODETEAM_SESSION is refused; Bob's shell has none)
$V2/bin/codeteam2 say <manifest> [--no-wake] general Bob NOTE <name> "..."
                                         # --no-wake: never starts the target; a running session gets it as a prompt,
                                         # a sleeping one gets it when it next runs (the orchestrator's `all` works the
                                         # same way); passed on to another team's say, including link:<team> and a link
                                         # to another team's assistant; refused for this team's external assistants'
                                         # channels and an assistant's own links (v1's post)
                                         # Orc-<Product> and link:<name> find the other team's manifest beside the
                                         # sender's manifest, then in the codeteam checkout's teams/ folder, never the
                                         # sender's own; with none found link: is refused, nothing sent, naming
                                         # `codeteam2 say <its manifest> general <sender> <TYPE> Orc-<name> "<text>"`;
                                         # a link:<team> message that forwards successfully also appends v1's line to
                                         # the link log (team-links/<a>--<b>.log)
$V2/bin/codeteam2 handoff <manifest> [--read [SEAT]]   # write your seat's handoff from standard input;
                                         # --read prints a seat's handoff (yours by default)
$V2/bin/codeteam2 decide <manifest> <subject> <text...> [--by WHO] [--scope repo|central]   # record the decision on a subject;
                                         # the one it replaces is kept as replaced; a retire that failed prints
                                         # 'retire <fact_id>: <state>' (plus ' (<reason>)') and exits 1 when
                                         # still active or unknown
$V2/bin/codeteam2 decisions <manifest> [words...] [--replaced] [--scope repo|central]   # the matching decisions, newest first
$V2/bin/codeteam2 milestone-status <manifest> [text...] [--scope repo|central]   # set the milestone status, or print it with no text
                                         # first line: date, then ' | WHO' if stored (date alone on moot);
                                         # next line: status text; if unset: No milestone status.
                                         # setting it reports a failed retire as decide does
$V2/bin/codeteam2 tail <manifest>        # follow the team's messages live
$V2/bin/codeteam2 deck [teams...] [--json|--pane|--web [--port N]] [--no-motion]   # read-only live dashboard of every team
herdr session attach codeteam            # watch it all live (ctrl+b q detaches; everything keeps running)
$V2/bin/codeteam2 drop <manifest> <id...>   # take queued, held, or prompted-but-no-turn-yet messages out of
                                            # the queue (kept on record); one line per id, exit 1 if any was not dropped
$V2/bin/codeteam2 down <manifest> [--close]   # end every session; --close then removes the team's finished
                                         # terminals, the loop's included, and names each live one (a live
                                         # loop as `loop`); the workspace is not closed
```

`halt` interrupts an hc seat still mid-turn through hc (`Terminals.interrupt`, then `/exit`) and waits on hc's get.

`handoff`, `decide`, `decisions` and `milestone-status` check your seat (`CODETEAM_SESSION`) against the team's
memory policy before reading or writing. Without a seat or the required access, the command names the reason and
exits non-zero without reading or writing team memory. Reading another seat's handoff with `handoff --read SEAT`
requires `team` handoff access, checked before the command answers about the name: a caller whose access does not
cover it gets the access refusal, never "no session named". `SEAT` is a seat key, or a display name only one seat of
the team has; a name two seats share is refused, naming their seat keys, and nothing is read or written. A
`CODETEAM_SESSION` that names a display two seats share is refused the same way by `handoff`, `decide` and
`milestone-status`, and an unknown `CODETEAM_SESSION` is refused as naming no session, both before any access check.
`handoff` stamps the handoff with a full UTC time (`YYYY-MM-DDTHH:MM:SSZ`). `handoff --read` reads only through team
memory, with no old-file fallback. At cutover `ccdan init` carries each available old `ledger/reports/handoff.md` once unless the seat already has a 2.x handoff; it leaves the old file in place. `decide --by WHO` names the
decider; it does not give you permission to write.
The commands also exit non-zero if the team's store (moot or files) does not answer.

When MOOT is unavailable or a report write fails, the current team's Director can
save a new Markdown report without sending mail with `codeteam2 say <manifest>
reports <Director> REPORT <name>.md '<report>'`. The command writes under the
Director's `design/<Director>/ledger/reports/`, prints the path and refuses an
existing file, an invalid basename, empty text or a different sender or team.
The Director reads it back and sends its path in the reply.

Each send to a recorded address, including startup mail in the first prompt,
records the message ID, address and attempt in the live run. At run end, the
entries become `delivered_count` and `redelivered_count` (the sum of attempts
beyond the first); a new run starts the counts and attempts afresh.

`--scope central` on `decide`, `decisions` and `milestone-status` uses the machine's central memory
(`[memory.central]` in `~/.codeteam/machine.toml`). It is checked through the same access policy and refused,
naming the rule, for roles whose central is none, and refused, naming `machine.toml` and `[memory.central]`, while
central is not set up. The default is repo.

A team needs a `[v2]` table in its manifest; every key is optional:

| Key | Default | What it does |
|---|---|---|
| `herdr_session` | `codeteam` | the herdr session the team runs in |
| `cap` | 16 | lanes awake at once |
| `swap_idle_min` | 20 | at the cap, a lane idle this long with nothing waiting makes room |
| `idle_exit_h` | 1 | a session idle this long with nothing waiting is ended (0: never); never the orchestrator or a designer, nor a session Bob put on hold (`team/held/<key>`) or one whose pane shows a subagent's view or a permission prompt; a lane ended this way gets `make zone-clean` in its zone folder once it has exited |
| `keep_awake` | [] | more sessions never ended for being idle |
| `idle_mode` | compact | `"clear"`: the loop clears an idle staff session or ends an idle lane instead of compacting it only if team memory returns a fresh handoff (the Idle sessions row); any other value is compact |
| `refresh_idle_min` | 50 | an idle session's refresh starts this long after its last transcript record (0: off) |
| `refresh_cold_min` | 58 | and not this long after it: past it the 1-hour cache may be cold |
| `refresh_min_tokens` | 150000 | the least context (its last turn's input + cache tokens) worth a refresh |
| `refresh_skip` | [] | sessions skipped for automatic refreshes. An explicit context warning or `compact-now` still takes priority |
| `refresh_commands` | /refocus, /prepare-for-compact, /compact <keep the handoff>, /recover-from-compact | what an idle refresh types, one per turn |
| `blocked_alert_min` | 2 | a blocked session is reported after this long |
| `gather_s` | 30 | a cold session's mail waits up to this long for more to join its prompt |
| `warm_s` | 3300 on the 1-hour cache, 240 on 5 minutes | a session whose turn ended this recently gets its mail at once |
| `typing_guard` | true | hold a herdr-pane session's mail while its input box holds unsent text; there is no typing hold for hc seats, where hc's send waits up to 60 s after a person's last key. The loop sends mail only to a live recorded hc address |
| `draft_alert_min` | 10 | tell Bob, once, when a person's unsent text (not for hc seats; the loop's own paste is not held) or a pane showing a subagent's view has held a session this long while real mail (not ride-along) is queued for it |
| `patrol_min` | 30 | v1's patrol checks (0: off) |
| `mail_in_first_prompt` | true | a session started for mail gets it in its first prompt |
| `retry_watchdog` | true | Claude Code's unattended retry mode for 429/529 and usage limits |
| `status_lists` | false | only the boolean true turns it on; sessions share Claude Code task lists: CLAUDE_CODE_TASK_LIST_ID=<product>-orc for the orchestrator, <product>-milestones for the designers, <product>-<lane> for each lane's coordinator, none for other staff; the deck shows the <product>-milestones list (from ~/.claude/tasks) in its milestones panel, a block per status_lists team whose list has tasks, list lines (exception or summary lines) or "lists ?" (its lists could not be read), whether the team is up, down or HALTED; the loop then gives the orchestrator the lists' exception lines (each when it first appears, and again only after it clears and returns) and the designers the milestone summary (when it changes) with their next prompt (`codeteam2 lists`) |
| `lists_stale_h` | 4 | hours a task in progress may go unchanged before `codeteam2 lists` and the patrol report it; also when a milestone summary counts it stalled |
| `lists_milestone_h` | 4 | hours a current milestone may go with no task changed |
| `poll_s` | 2 | seconds the loop normally pauses between iterations; after deferring a planned action, it pauses for the shorter of 1 s and `poll_s`, at most 10 times in a row before one `poll_s` pause |
| `resume` | false | sessions the loop starts resume their last conversation (only when its transcript is under the launch cwd) instead of starting fresh; After a start's first turn, the agents its transcript lists are checked against those its role allows. A start missing some is resumed (held back while background work is running in it). A seat whose role allows request-lead and whose list lacks it is resumed again after each resume that leaves it lacking request-lead, up to three resumes for one start, each taking its turn in the machine-wide resume record; any other missing type gets one resume. A seat whose list already has request-lead is never resumed: the missing types are logged and the seat is left as it is. After a resume the list is the last one shown, changed by the delta lines since, and logged. A seat still lacking types after its last resume, or whose resume was cancelled because background work runs, or that is left unresumed because it has request-lead, gets one NOTE to the orchestrator per start, naming the types (none when it is the orchestrator), and a herdr notification (SPEC-agent-check-2026-12-02) |
| `lane_model`, `staff_model`, `agent`, `mcp` | manifest's | overrides for v2 sessions (`agent = ""`: no --agent) |

Process commands stay v1's: `codeteam unit|squash|push-up|integrate|promote|approve|sweep ... <manifest>`.

## Files

- `codeteam2/herdr/`: herdr CLI client.
- `codeteam2/store/`: the message store (SQLite now, moot later; one interface).
- `../lib/dan/team/` manages sessions, launch scripts, roles and state. `codeteam2/program.py` loads v1,
  selects the codeteam2 runtime verbs and supplies the seat, file and clock ports.
- `../lib/dan/lists/` reads task lists and builds milestone summaries and exceptions.
- `../lib/dan/scheduler/`: layout in herdr, and the loop (`plan.py` holds its rules as a pure function; Runtime's
  methods are in `runtime_<method>.py`, bound in `runtime.py`).
- `../lib/dan/screen/`: reading a session's screen: unsent text in its input box, a permission question, Claude Code's API retry line.
- `../lib/dan/patrol/`: v1's patrol checks, run by the loop.
- `../lib/dan/policy/stalled_waits.py`: the STALLED WAIT rule (pure); `../lib/dan/patrol/patrol_stalled_waits.py` reads the team for it.
- `../lib/dan/cli/` implements the verbs parsed by `codeteam2/cli.py`.
- `../lib/dan/plugin/` implements the herdr plugin actions configured in `plugin/`.
- `../lib/dan/deck/` collects and displays snapshots. `codeteam2/deck_app.py` selects the output mode.
- `tests/`: the unit tests, grouped by part. `test_scheduler_*.py`, `test_tick_stagger.py` and `test_up_start.py`: the
  loop’s rules. `test_loop.py` runs the loop against a fake herdr; `test_herdr.py`, `test_herdr_client.py`: herdr; `test_plugin_layer.py`,
  `test_wake_run.py`: the plugin; `test_store_store.py`: `real_mail`; `integration/test_store_sqlite.py`: the store on a real sqlite file; `test_team_launch.py`: launch parity with v1;
  `test_team_roles.py`: the role rewrites; `test_cmd_entry_point.py`: the entry point; `test_v2.py`: screen, patrol and
  task-list focus. `tests/integration/` holds the ones that cross parts; `integration/test_scheduler_tab.py` and
  `integration/test_scheduler_timed_wake.py` run the loop's real Runtime for seat tabs and the timed wake, and
  `integration/test_scheduler_seat_end_to_end.py` runs a seat end to end on a real hc.
- `teams/smoke.toml`, `smoke/claude/`: the smoke team (sandbox only).
- `smoke/run.py` (steps in `smoke/smoke_run/`): a repeatable smoke run (fresh project and team, one task, checked end to end;
  `--herdr-session` runs it away from real teams).
- `codeteam2/transport/`: MootPushTransport, planned and not built. Mail is delivered through
  `../lib/dan/seat/terminals_transport.py`. The loop reads a seat's screen and presses its keys only at the seat's
  live recorded hc address; a seat with no live recorded address gets nothing. Mail goes only to that address. A send
  that starts no turn is put back through the no-turn path: held after three prompts, nothing stays marked delivered.
  A slash command the loop types (/clear, /compact, /mcp reconnect, /exit) counts as delivered when send returns,
  started or not, and is never redelivered; a /compact starts its compaction grace then. The typing hold, the draft
  alert and the TYPING status note are gone for hc seats; hc's send waits up to 60 s after a person's last key. The
  screen pass runs only for a blocked seat or one with an open subagent-view hold.
- `../lib/dan/team/task_list_env.py`: the task list variable a session's launch script exports.
- `../lib/dan/team/task_list_unset.py`: the launch script line that unsets an inherited task list when the session gets none.

## The herdr plugin (optional)

The plugin is a thin layer over the commands above: `codeteam2 plugin <command>`, run by herdr.

```bash
herdr plugin link ~/devlop/team-dan/design/dan/v2/plugin               # once; global to your user, inert until teams are listed
$EDITOR "$(herdr plugin config-dir codeteam.v2)/teams.toml"  # the teams it manages
```

```toml
[[team]]
manifest = "~/devlop/team-dan/design/dan/teams/forge.toml"
```

`codeteam init` can add the team's `[[team]]` entry through `codeteam2.plugin_ports.register` and `dan.plugin.add_team.add_team`: `register` defaults to `autostart=False`, and init calls it without an `autostart` argument. The entry
is appended with `autostart = false` only when no entry resolves to the same manifest; the manifest written is the
absolute path as given (a symlinked `teams/<team>.toml` keeps its name); the file is replaced atomically with its
mode kept; the rest of the file is left as it was.
Hand-editing still works.

The plugin no longer starts teams; its teams.toml only lists the teams its board and actions show.

| Action | What it does |
|---|---|
| `codeteam.v2.board` | every team's sessions, state and mail, refreshed (q closes) |
| `codeteam.v2.say` | message the team from you: who to, what kind, what |
| `codeteam.v2.tail` | follow the team's messages |
| `codeteam.v2.questions` | the team's open questions (`team/questions.md`) |
| `codeteam.v2.wake` / `.sleep` | start or end the session in the focused pane (a lane still waits for the lane cap; wake returns at once and launch's outcome follows as a notice; sleep leaves a session whose background work runs) |

To put them on keys, add to `~/.config/herdr/config.toml`:

```toml
[[keys.command]]
key = "prefix+B"
type = "plugin_action"
command = "codeteam.v2.board"
description = "codeteam board"

[[keys.command]]
key = "prefix+M"
type = "plugin_action"
command = "codeteam.v2.say"
description = "message the team"
```

The plugin acts only in herdr sessions that its teams use (a team's `[v2] herdr_session`, default `codeteam`).
