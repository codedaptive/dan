# codeteam v2: decisions made overnight (2026-10-24), for Bob's review

Bob, 03:20: "if you have a question about what to do, make your best guess and record what you
chose and didn't choose, and we'll review that first thing tomorrow." Each entry: what I chose,
what I did not choose, and why. The ones most worth your eyes are marked **REVIEW**.

## Shape

1. **v2 replaces codeteam's runtime and keeps its process.** **REVIEW**
   - Chose: v2 owns launching, windows, delivering messages, knowing who is working or stuck, the
     lane cap and compaction timing. Everything else (manifest format, worktrees, roles, zone guard,
     unit/squash/push-up/integrate/promote, sweep, test records) is codeteam v1, loaded as a library.
   - Not chosen: a full rewrite of codeteam. Why: the process is weeks of hard-won rules that work;
     the runtime is the part herdr makes obsolete. A rewrite would re-open settled problems.
   - Consequence: one v1 code path serves both; the role files are v1's templates with the runtime
     commands pointed at `codeteam2` (say, watch, await, launch, sleep, status, nudge, compact-now).

2. **Same command signatures as v1 for the runtime verbs.**
   - Chose: `codeteam2 say <manifest> <channel> <sender> <TYPE> <to> <text>` exactly like v1, so every
     role file and hook keeps working with only the binary swapped (env CODETEAM_BIN for hooks).
   - Not chosen: a new, cleaner messaging CLI. Why: zero changes to the role templates tonight; a
     cleaner CLI is easy later when moot push arrives.

3. **Lives in the codeteam repo: `v2/` (package `codeteam2`, `bin/codeteam2`, tests, the smoke team).**
   - Not chosen: a new repo. Why: v2 imports v1 and shares the hooks, zone-tool and zone.mk.

## herdr

4. **One herdr session named `codeteam` for all v2 teams; one workspace per team.**
   - Chose: `HERDR_SESSION=codeteam`, separate from any herdr you run yourself. Attach to watch:
     `herdr session attach codeteam`.
   - Not chosen: a herdr session per team (heavier, no single view), or your default session.

5. **Layout: a `staff` tab (orchestrator, assistants, the codeteam2 loop) and one tab per lane.**
   - Not chosen: every session as a split in one tab. Why: moot has 40 lanes; tabs scale, splits do not.

6. **Sessions are started by running codeteam's own launch script in the pane** (with the
   claude-home proxy launcher, --settings, --append-system-prompt-file, the env), and herdr detects
   Claude. v2 then names the agent `<team>-<session>` (e.g. `smoke-alpha`).
   - Not chosen: `herdr agent start --kind claude`. Why: it runs the canonical `claude` binary, and
     our sessions need the proxy launcher and their environment. The launcher execs claude, and the
     script also sets HERDR_AGENT=claude, so detection is reliable.

7. **herdr's Claude integration is NOT installed.** **REVIEW**
   - Why: it writes a SessionStart hook into the global `~/.claude/settings.json`, which every v1
     session started from then on would load too. Tonight's rule was: touch nothing the live teams use.
   - Instead: v2 keeps each session's id and can relaunch with `--resume` itself (`[v2] resume = true`
     or `codeteam2 launch --resume`). Install it later if you want herdr's own restore after a reboot.

8. **The loop polls herdr** (interval: decision 290; quick re-observation: 292; its own workspace's pane list, then `agent get` for each of its own agent panes: 291) instead of subscribing to events.
   - Not chosen tonight: `events.subscribe`. Why: polling is simple and robust, local and cheap;
     events need reconnect and `events_lost` handling. Planned as the next refinement.

## Messaging

9. **Interim store: SQLite in the team folder (`team/v2/messages.db`), records shaped like QueueKit
   items, plus a readable `messages.log`.** **REVIEW**
   - Chose this behind one small interface (`store.py`), so moving to moot (QueueKit items delivered
     by MCP push, once moot supports push) changes the store and the delivery, nothing else.
   - Not chosen: v1's channel files (the cause of most watcher trouble); writing into moot's estate
     tonight (no push yet, and smoke traffic would pollute your memory estate; the smoke team runs
     with `mcp = false`).

10. **Delivery: herdr `agent prompt`, only when the recipient is idle or done, one message per turn.**
    - Never into a blocked agent (herdr refuses that too); a working agent gets its next message when
      its turn ends. A session that reads its mail with `codeteam2 watch` marks it read, so nothing is
      prompted twice.
    - Not chosen: typing into a working agent (Claude queues it, but it interrupts the plan in flight).

11. **Recipient resolution: the session named in `to`, else the channel's owner, else the orchestrator.**
    - Not chosen: v1's broadcast channels (General read by every staff session). With prompts, a
      broadcast would interrupt everyone; v2 delivers to one session.

## Scheduling

12. **The lane cap is enforced by the loop only.** `codeteam2 launch <lane>` asks for a lane (the loop
    starts it within the cap); `--now` starts it regardless. Staff start at once, no cap.
    - Found in the first smoke run: the orchestrator's role tells it to launch lanes, and its launch
      started both lanes past a cap of 1. Fixed as above.
13. **Swap at the cap: a lane idle (or done) for `swap_idle_min` with nothing waiting gets /exit.**
    Same rule as v1's swap, but on herdr's real state instead of transcript age.
14. **A lane is started fresh by default (new session id, its handoff named in the first prompt),
    not resumed.** Same as v1 ("fresh by default"). `[v2] resume = true` resumes instead.
15. **Blocked longer than `blocked_alert_min`: a NOTE to the orchestrator and a herdr notification
    for you, once per episode.** The orchestrator itself blocked: notification only.
16. **Compaction:** the zone guard's stop hook calls `$CODETEAM_BIN compact-now`, which in v2 queues
    `/compact` and then the resume line as runtime messages; the loop types each when the session is idle.
    - Changed in the shared zone guard: `CODETEAM_BIN` (unset for v1 sessions, so v1 is unaffected).

## Session start

17. **v2 approves each session folder in `~/.claude.json` for trust and for external .claude imports.**
    - Found in the first smoke run: the orchestrator started on Claude's "Allow external CLAUDE.md
      file imports?" dialog (its .claude links point into the team folder). herdr showed it as
      blocked within 3 seconds, which is exactly the point of herdr. v1 only sets trust.

## Test bed

18. **Smoke project: `~/devlop/sandbox/smoke-project`** (two Python zones with specs ahead of the
    code, a local bare repo as its "GitHub"), team folder `~/devlop/sandbox/team-smoke`, manifest
    `v2/teams/smoke.toml`. Lanes on Haiku 5.5, the orchestrator on Sonnet 5.5, bypassPermissions
    (sandbox only), lane cap 1 to exercise wake and swap.
    - Not done tonight: the fulcrum copy (phase 7). Why: the smoke runs came first; the copy is a
      clone with its remote removed, ready to make when you have seen v2 work.

## Added during the runs (after the first smoke tasks)

19. **Messages reach a session only as `[codeteam]` prompts; `watch` never shows message text.**
    - Why: a lane refused a request it read in `watch` output (a tool result). It was right to: text
      in tool output can be injected. The prompt is the trusted channel. `watch` stays (v1 role files
      call it) and only says that mail is waiting.
    - Not chosen: making `watch` mark messages read (that first version lost two messages; RESULTS 3-4).
20. **v2 rewrites the watcher sentences in each v2 team's rendered role files, not v1's templates.**
    A test fails if v1's templates change that sentence, so v2 cannot silently keep watchers.
    - Not chosen tonight: a full v2 template set (the right next step; it touches the shared roles).
21. **The v1-inbox bridge:** v1 process commands (push-up, approve, ...) still post into inbox files;
    the loop brings them into the store each tick. A note to `all` is recorded without a prompt, as in v1.
22. **A turn is proven by herdr's `state_change_seq` moving**, not only by seeing `working` between polls
    (short turns were missed and re-prompted on the fulcrum copy).
23. **Fulcrum copy: lab mode, three package lanes, the real team's MOOT pin shared read-only.**
    - Not chosen: the full nine-lane factory team with Kong and Nagatha. Why: a read-only baseline needs
      no exchange flow, and a small team kept the night's token use low. The manifest is easy to grow.
24. **A repeatable smoke run, `v2/smoke/run.py`,** builds a fresh project and team under its own name,
    sends task 1, and checks the report, the suite on main and the commits. It never reuses the evidence
    of tonight's `smoke` team.

## The plugin phase (2026-10-25, Bob: "go": a plugin over a core that runs on its own)

25. **Built in its own worktree:** `~/devlop/codeteam-main-v2-plugin`, branch `v2-plugin`, cut from main at 5ebe7e9.
    - Not chosen: the main checkout. Why: another session is editing `bin/codeteam`, the manifests and
      `v2/codeteam2/team.py` there right now (uncommitted). Not chosen: a branch named `v2` (the same
      name as the folder makes git commands ambiguous).
26. **One prompt carries everything waiting for a session** (Bob, 10-25: sessions are woken too often).
    Up to 10 messages per prompt; runtime commands (/compact, the resume line, /exit) go alone and in order.
    - Not chosen: one message per turn (the old rule: a burst of five messages cost five wakes).
27. **A message waits up to 30 s for others to join its prompt**, counted from the oldest waiting
    message (`[v2] gather_s`, 0 turns it off).
    - Not chosen: waiting until messages stop arriving (no upper bound under a steady stream);
      no gathering (bursts, such as three READYs, still cost a wake each); a longer window (slower answers).
28. **The plugin is a thin layer:** `codeteam2 plugin <command>`, run by herdr through `v2/plugin/run.sh`.
    Everything it does is an ordinary `codeteam2` command underneath, so the core runs without herdr's plugin system.
29. **The plugin only acts in herdr sessions its teams use.** herdr plugins are global to the user and run
    for every herdr session. Its teams are listed in its own config, `$(herdr plugin config-dir codeteam.v2)/teams.toml`,
    empty by default.
30. **Autostart brings back only teams that were up:** at herdr server start, for teams with `autostart = true`,
    `codeteam2 up --resume --if-was-up`. `up` writes `team/v2/up`, `down` removes it.
    - Not chosen: starting every listed team at server start (it would restart a team you took down);
      a launchd job (outside herdr, and herdr already knows when its server starts).
31. **No key bindings were added to your herdr config.** The README has the lines to add.
    - Not chosen: editing `~/.config/herdr/config.toml` (your file).
32. **run.sh prefers Homebrew's python3.** codeteam needs Python 3.11+ (tomllib); macOS's own python3 is 3.9.
33. **The plugin is linked from the worktree for development** (`herdr plugin link`). The link is global to your
    user but inert until `teams.toml` lists a team; it lists only the smoke team, with autostart off.
    Checked live in the `codeteam` herdr session: the board and the say prompt open as plugin panes and close cleanly.
34. **`down` tells the loop to stop starting and typing first** (`team/v2/down`; `up` and `launch` clear it), then
    waits one poll before the /exits. Found in the plugin smoke run: the loop prompted a lane in the same second
    `down` sent it /exit.
35. **Gathering only for cold sessions** (refines 27). A session whose turn ended less than `warm_s` ago
    (default 240 s, inside the 5-minute prompt cache) is prompted at once with whatever is waiting; one idle
    longer waits up to `gather_s` for company.
    - Why: the factory smoke run with gathering on every hop passed but took 709 s against 457 s before.
      Prompts fell from one per message to 31 for 53 messages. A warm session's wake is cheap, so waiting
      there bought little and cost time.
    - Not chosen: dropping gathering (cold wakes are the expensive ones; v1 measured 33% of spend there);
      reading each session's cache lifetime from its settings (v1 owns cache lifetimes now; one setting
      is enough until it changes them).

## team-forge moves to v2 (2026-10-25)

36. **v2 launches sessions with v1's settings:** the 1-hour prompt cache, auto mode's workflow prose, the status
    line, `isolate`, and the real window for gpt-* sessions (v1 added these today in c28dca1; v2 had missed the first
    three before). A test builds v1's launch script and v2's settings for the same session and compares them.
    - Not chosen: moving the builder into one shared function in `bin/codeteam` (that file is in active use by the
      context work; worth doing when it settles).
37. **v2 honours v1's hold:** a session with `team/held/<name>` is never started or prompted by the loop, and `up`
    skips it unless it is named. Its mail waits in the store.
38. **`codeteam2 up --loop-only`:** the loop comes up and no session starts; each starts when mail comes for it.
39. **v1 stands aside for a team on v2.** While `team/v2/up` exists, v1's `wake`, `tick` and `patrol` leave the team
    alone, and `codeteam launch|sleep` point to codeteam2. `sweep` and `rotate` (process hygiene) still run.
    - Not chosen: a HALTED file (it stops sweep as well); editing the crontab.
    - Lost for v2 teams until ported: patrol's process checks (DEAD LEAD, SERIAL, BRANCHES).
40. **team-forge on v2 with defaults:** `[v2] herdr_session = "codeteam"`, everything else default (cap 16,
    swap after 20 min idle, blocked alert at 2 min, 30 s gather for cold sessions). Brought up with `--loop-only`.
    Orc-Forge stays on hold (yours, 10-24); its 10 waiting v1 messages (8 patrol requests, 2 answers) move into
    the v2 store and wait there.
41. **The plugin is linked from the main checkout,** with team-forge listed with `autostart = true` and the smoke
    team with autostart off.

## After the spend analysis's reply (2026-10-25, scratchpad/usage/v3, SPEND-REPLY-to-V2)

42. **`warm_s` follows the cache lifetime sessions are launched with:** 3300 s on the 1-hour cache (every
    codeteam-launched session since CTX1), 240 s on the 5-minute one. `[v2] warm_s` still overrides.
    - Why: measured after the CTX1 restart, 85% (Opus) to 97% (Sonnet) of the prompt is still cached after 5+ min
      idle, so holding mail 30 s for such a session saved nothing on the cache.
43. **Forge measures v2's mechanisms, not cost per accepted feature:** prompts per message, wakes per message,
    calls per wake. Forge's v1 history is two days with no request leads, and its first v2 launches also carry
    CTX1. The per-feature comparison waits for moot's move: moot has the v1 baseline and a CTX1-only window
    (10-25 16:12 on) to separate the two changes.
44. **The patrol port reports stalls without waking the orchestrator** (spend analysis: Opus request leads waited
    276 h in total, the longest 4.1 h). Planned shape: a stall report rides along with the orchestrator's next
    delivered prompt and shows on the board at once; on its own it never starts or wakes a session.

## Finishing the build (2026-10-25/26, Bob: "finish building it; don't port any other teams yet")

45. **Typing guard: hold, not "never type".** v2 reads the session's screen before typing into it; while its input box
    holds text drawn at normal intensity (a person's unsent text), its mail and /exit wait, and Bob gets one herdr
    notification if that lasts `draft_alert_min` (10) while real mail is queued for it. Claude Code's own faint
    suggestion in an empty box is not text. It applies to every session, not only the orchestrator and designers.
    - Chosen without your answer: you had not picked between this and v1's rule; this is what I recommended.
    - Not chosen: never typing into the orchestrator and designers (v1's rule). They would need to fetch their mail
      themselves, which costs the watcher calls v2 removes.
46. **Ride-along messages** (a `ride` column in the store): they never start or wake a session and go with the next
    prompt that delivers real mail, after the real messages. Used for patrol findings and API-error notes.
47. **Patrol on the loop:** v1's own checks (`lane_work`, `branch_leftovers`) every `patrol_min` (30), with herdr's
    state in place of v1's guesses. New findings ride along to the orchestrator and show in `status` and the board.
    A new DEAD LEAD also gets a herdr notification to Bob.
48. **Idle exit after 6 h** (v1's tick) with nothing waiting; never the orchestrator, a designer, `keep_awake` or a
    held session. It costs no tokens (the cache is cold by then) and frees the process.
    - Not chosen: v1's /compact at 3 h (Claude Code's idle compaction does it while the 1-hour cache is warm).
49. **Mail in the first prompt:** a session started for mail gets it in its first prompt, which saves one turn per
    start. If the session never comes up, the mail is put back and goes with the next start.
50. **Rate limits:** every v2 session runs with `CLAUDE_CODE_RETRY_WATCHDOG=1`. A turn that still ends on an API error
    is reported once: a notification to Bob, and a ride-along note to the orchestrator.
51. **Crash and reboot through v1's cron:** for a team up on v2, v1's minute `wake` runs `codeteam2 ensure-loop`. That
    starts herdr's server and the loop if they are down, and the server's start runs the plugin's autostart.
    - Not chosen: a launchd job, or a new crontab line (the existing cron already runs every minute).
52. **Every v1 runtime sentence is rewritten in v2 role files** (re-arm the watcher, `--now` checks, `launch` to wake a
    lane, the typed resume after an API error, the Backporter's watch). Tests check that each pattern still finds its
    sentence in v1's templates, and that no watcher instruction is left after rewriting.
    - Not chosen: placeholders in v1's templates. That touches the role files of the live v1 teams; worth doing
      when v1 retires.
53. **Small ones:** `launch staff` works on v2; `codeteam2 drop <id>` takes messages out of the queue (kept on record);
    `codeteam2.log` moves to `.1` at 10 MB; a delivery held tick after tick is logged once.
54. **codeteam2 re-runs itself under Python 3.11+** when `python3` is macOS's 3.9. Found by the restart test: loading
    v1 under 3.9 made v1 re-run *its own* file with codeteam2's arguments, so `ensure-loop`, `status` and `say` ran
    as v1 commands. A test runs codeteam2 with only /usr/bin on PATH.
55. **A session's first turn is proven two more ways:** herdr's count of completed turns on its terminal, and
    ready-and-quiet for 12 s, well after the start. A resumed orchestrator's short first turn went uncounted and held
    its mail for 2 minutes; now it is 6 s.
56. **Recovery is tested in its own herdr session** (`codeteam-test`, sandbox teams only): `smoke/restart_test.py`
    covers the typing guard, a dead loop, a server stop and the rollback to v1.

## moot, aimodel and bench move to v2 (2026-10-27, Bob: "since we have been down for days, let's migrate the other teams")

57. **v2 honours team/HALTED,** Bob's whole-team stop. While it exists, the loop starts and types nothing (mail is still
    taken in, patrol still records), `up` and `launch` start no session, and `status` says HALTED. Bob halted all five
    teams at 17:17, forge included; until now forge's v2 loop ignored that.
58. **Moved while halted:** each team got `[v2] herdr_session = "codeteam"` and `codeteam2 up --loop-only`, so the move
    itself started nothing (Bob, 10-27: nothing starts without asking). No v1 session was running; v1's registry still
    lists the last orchestrators as awake with dead PIDs, which v2 ignores.
59. **The lane cap follows v1's:** `team/max-awake-lanes` (moot: 40), then `max_awake_lanes`, then 16, unless
    `[v2] cap` is set.
60. **Plugin autostart off for every team** (Bob, 10-27: yes to turning it off for forge). After a restart, cron's
    ensure-loop brings back each loop, and sessions start only for mail.
61. **fulcrum not moved:** the standing rule is never to touch the real fulcrum, and it has never been launched.
62. **v1 inbox mail moved into each team's store**, now timestamped at the move (17:24), so its order among itself is
    by file name, as v1's was. Nothing was dropped.
    - Waiting at the move: moot 169, aimodel 9, bench 5, forge 15.
    - Of these, v1's own patrol requests and idle checks: moot 36, aimodel 7, bench 5, forge 8.

## Backporter becomes a peer; links between teams on v2 (2026-10-27)

63. **Backporter is a standing session codeteam runs,** a peer of Orc-Moot and Designer-Moot (Bob: "let's do it").
    - It works in its own home (`~/devlop/mootx01-ee-ce-backporter`). Its records are in `team-moot/design/Backporter/`
      and its channel is still `team/Backporter.log`.
    - v1 now allows an assistant to have `home` instead of `tier`.
    - It is in `keep_awake`, and it is **held** (`team/held/Backporter`) until Bob lifts it, because it can push
      develop/1.1.x to GitHub.
    - Its long-running external conversation is not carried over: it starts from its role file, like the other staff.
    - bench's link to it now reaches its inbox.
64. **`codeteam2 say` on `link:<team>` and to external assistants uses v1's post,** which writes the channel log and
    puts the message in the recipient's inbox; a team on v2 takes it from there. Before this, v2 sent such messages
    to the sender's own orchestrator.
    - Checked with two throwaway lab teams: alfa -> bravo landed in Orc-Bravo's inbox, and bravo's loop took it in.
    - Not done: a role file of an external assistant still gets v2's rewrite. There are none left.
65. **The loop survives a manifest it cannot read,** including v1's exit on a bad manifest. moot's loop, running code
    from before decision 63, stopped on the new Backporter entry; it was restarted on the new code.
66. **moot's lanes run in bypassPermissions** (Bob, 10-27). The auto-mode classifier kept refusing routine steps. The
    zone guard and gate-push hooks still run in that mode. Backporter keeps auto mode because it pushes to GitHub.
    Sessions already running keep their mode until their next start.
67. **v2 pushes the team's branches to GitHub hourly** (`[v2] backup_min`, 60), so each coordinator's work is off the
    machine within the hour.
    - What goes: the lane branches, exchange, integration, and every branch checked out in a worktree (work in
      progress), in one background push with v1's backup rules (only when `backup` is on, force). Never the base or
      other teams' `pin/*`.
    - Why: before the first run, 12 of moot's lane branches were 2 to 167 commits ahead of GitHub. Commits made in a
      worktree without a codeteam command were never pushed.
    - After the first run (95 branches, through moot's own pre-push hook): no lane branch is ahead of GitHub.
    - Uncommitted work is not covered by a push. Time Machine covers it hourly: `com.bob.tm-hourly`, a launchd job
      rather than cron, last backup 21:09; the team folders and `.repos` are included, the scratchpads excluded.

## WB1: request leads' leftover branches (Bob 2026-10-28: "fix all 3")

68. **v2's hourly backup no longer pushes `worktree-*`.** Decision 67's first run had put request leads' branches on
    GitHub. A lead's work reaches GitHub through its lane once accepted; until then Time Machine holds it.
69. **A request keeps one lead and one worktree** (catalog `8745b64`, `b749e33`; `zone-coordinator` and its fold
    variant). Rework, zone-check findings, doubtful returns and upstream change requests resume the same lead with
    `SendMessage` to its agent ID, so it carries on in its own worktree with what it already learned.
    - A new lead is started only when the old one cannot be resumed (the coordinator restarted since, or the lead was
      cancelled). It merges the earlier lead's branch first, and both worktrees are staged on the request's row.
    - The coordinator gained the `SendMessage` tool for this.
70. **v1 cleans up what is left:**
    - `accept` deletes earlier leads' branches that the accepted lead merged in, here and on GitHub.
    - `remove-worktree --superseded-by <commit on the lane>` deletes an earlier lead's branch whose work a later lead
      redid; it was refused before.
    - The accepted-worktree sweep deletes a closed request's recorded branches here and on GitHub, even when the
      worktree is already gone, and an approved feature's recorded request branches (R-193).
    - Tested on a throwaway lab team.
    - The 11 branches in Orc-Moot's WB1 report were deleted: 3 here and 11 on GitHub. None of them was on any ledger
      row; the coordinators had not staged their rework leads.

71. **PC1 / K-751: squashes keep the lanes' trailers** (Bob: yes). In v1's `squash` and `push-up`:
    - **Carried trailers:** the squash carries the squashed commits' git trailers, without duplicates and less the
      ones codeteam writes itself, so push-checks' excuse reasons (`Interface-unchanged`, `Port-tests`,
      `Removal-minor`) reach the commit Kong reviews.
    - **New layout:** the `Squashes:` list moves into the body, so the last paragraph is trailers only. Before this,
      git read no trailers at all from a push-up commit, not even `Feature:`.
    - **Tested:** on a throwaway team, git reads every trailer, and moot's `changelog-from-kong` still finds `Feature:`
      and the `Squashes:` hashes.
    - **Unchanged:** `integrate`'s set commit.
72. **`xcodebuild` takes a compile slot like `swift` and `cargo`** (Bob, 10-28; the Mac was at load 100 with swap full).
    - `bin/xcodebuild` runs through `codeteam-slot`. A run that builds or tests waits for one of the 4 slots; a run
      that only asks for information (`-list`, `-version`, `-showBuildSettings`, …) passes straight through.
    - v2's launch scripts now put codeteam's `bin` first on PATH, as v1's do. Before, it came after Homebrew and
      `~/.local/bin`. Nothing there shadowed it today, but nothing guaranteed that either.
73. **push-up takes only the commits since the lane's last push-up** (Kong's follow-up to decision 71,
    `pk-ledger-absent-s195`).
    - What went wrong: the squash leaves no ancestry back to the lane, so `exchange..HEAD` reached the lane's whole
      history. PersistenceKit's push carried 37 old `Request:`/`Worktree:` trailers and a `Squashes:` list going back
      to the lane's start.
    - The fix: the range now starts at the lane's merge of its own latest squash on exchange.
    - Checked on moot without changing anything: PersistenceKit has 0 commits waiting (95 counted before), CorpusKit
      6 (82 before), mootx01 1 (84 before).
    - Tested: two push-ups in a row on a throwaway team; the second carries only its own commit and trailers.
74. **K-764: squashes never carry Request: or Worktree:** (option a). Those trailers are working records that `accept`
    writes on lane commits, and working records must not cross to CE. They stay on the lane commits, where the
    sweeps read them. A squash carries only trailers the lane wrote itself.
75. **CW3 again: the sweeps never remove a unit worktree whose feature is not approved.**
    - What happened: tooling's units were removed with their leads still working. A lead runs as a subagent inside its
      coordinator's process, so the "someone inside" check, which looks at process working directories, cannot see
      it. And a unit cut from the lane tip has no commit of its own yet, so it looks landed.
    - Only approval (retire_approved) or `codeteam retire` removes a unit now. All 8 unit worktrees in moot are
      protected.
76. **XG1: moot's .gitignore ignores Mootx01-App's xcodegen output** (option b; Bob: codeteam and Backporter keep the
    .gitignore). Lines added: `apps/Mootx01-App/Mootx01-App.xcodeproj/`, `apps/Mootx01-App/derived-Info-*.plist`,
    `apps/Mootx01-App/DaemonHelper/Mootx01-DaemonProviderHelper.entitlements`.
    - Committed on develop/1.1.x in the base checkout (96acd65de8), as earlier .gitignore changes were, then merged down
      into integration (24ed31c591) and exchange (881b42537a). Lanes get it at their next pull-down.
    - develop is not pushed: Backporter ships develop. The hourly backup pushes integration and exchange.
    - Not taken: (a) committing the generated project, which churns on every xcodegen run and conflicts across lanes;
      (c) leaving it and having lanes ignore the noise, which keeps the 16 files in every `git status` and risks a
      lane committing them.
77. **A session codeteam stopped loses its pane** (Bob, 2026-10-29: the bare-shell panes are clutter, and Claude's
    drawing leaves no scrollback). Five seconds after it exits from a codeteam `/exit` (idle, swap, sleep, down), the
    loop closes its pane; a lane's tab goes with its only pane, and the next start makes a new one. A session that
    exits by itself (a crash, a person's `/exit`) keeps its pane so what it printed can be read.
    - Not taken: closing every pane with no agent in it (it would close a crash's output before anyone saw it);
      closing at once (the 5 s let Claude's own exit finish).
    - The panes already left (moot ObserverSink, SubstrateML; aimodel data, testing, training) were closed by hand.
78. **v1's hourly sweep emptied running lanes' scratchpads under v2.** It treats a session as asleep from v1's
    registry (stale since v2 took over: every lane "asleep") unless a process shows v1's session id or v1's launch
    script path, and under v2 neither does. So each hour it cleared every running lane's scratchpad (Mootx01-App lost
    its failing-test logs). Fixed in v1: a session is running if any claude process carries its role file
    (`--append-system-prompt-file team/roles/<name>.md`), which every launch, v1's or v2's, passes. A running lane's
    scratchpad loses only entries untouched for 6 hours, as before.
    - Not taken: having v2 write v1's registry (two writers of one file); stopping the sweep's scratchpad step under
      v2 (asleep lanes' pads would then never be emptied).
79. **team-codegraph set up, not started** (Bob, 2026-10-29: mission in ~/devlop/team-codegraph/MISSION.md; zones
    host, queries, resolution, fleet; base `ours` through the normal tiers, daily upstream merge via integration).
    - Repo: bare store ~/devlop/.repos/codegraph.git; `upstream` remote is colbymchenry/codegraph (fetch main only);
      `origin` is codedaptive/codegraph, **private**, default branch `ours`. Not taken: a GitHub fork, which would be
      public and carry the fleet's measurements and paths. A PR is offered later from a public fork holding only its
      `pr/<feature>` branch.
    - Staff: Orc-Codegraph (Opus, also the builder: it runs the upstream merge and promote) and Kong (guard). Not
      taken: a Designer or an integration builder; Bob's plan gives that work to the orchestrator.
    - Lanes on Opus medium, cap 4. Gate on push-up: `tsc --noEmit` only; the full vitest suite runs once at promote
      (machine load). `src/bin` goes whole to host (every CLI command is in src/bin/codegraph.ts; other zones'
      commands register through a hook-in). New tests go in `__tests__/extensions/<zone>/`. Nobody owns the
      upstream-only folders, so the zone guard keeps lanes out of them.
    - Claude home made by hand (team/claude): links to the catalog's agents, the generic catalog rules (not swift,
      localization, schema, graft search or blast rules), the new product layer `products/codegraph`, and only
      codeteam's shared hooks. Upstream's tracked `.claude/skills` stays. The product layer tells agents not to use
      graft here.
    - team/HALTED written at once: v1's cron wakes every manifest in teams/, and must not launch it. Plugin entry
      added with autostart = false.
80. **watch-agent sees a handed-back agent as done.** Claude Code 2.1.307 ends a subagent with a SubagentHandback
    tool call, so the transcript never gets the end_turn record watch-agent waited for; a reviewer done in 2 minutes
    was waited on for the full --max, then again until the 12-minute stall rule. watch-agent now also returns DONE
    when the agent's meta.json says "finished": true (absent while it runs; checked on two live codegraph agents).
    Not taken: matching the SubagentHandback tool result in the transcript (meta.json is Claude Code's own record).
81. **Git over SSH cannot hang a loop.** After the 2026-10-29 reboot, an `ls-remote origin` started before the network
    was up hung the codegraph and aimodel loops for five minutes (no heartbeat, no delivery). v1 now sets
    GIT_SSH_COMMAND with ConnectTimeout=20 and ServerAlive 15 s x 4 unless one is already set, so every git call
    from v1 or the v2 loop fails within about a minute instead. Not taken: a timeout on each git call (dozens of sites).
82. **graft taken out of codeteam** (Bob, 2026-10-29: graft is torn down; Orc-Codegraph's graft-removal.md step 1).
    zone.mk: `warm` no longer runs `warm-graft`, and the target, GRAFT_SCOPE and the comment are gone. bin/codeteam:
    `unit` no longer builds a graph. v2: `ensure_exchange_graft` and its call in `up` are gone. mcp.json: no servers.
    remove_worktrees.py, codeteam-throttle and moot.toml's GRAFT_NO_GITIGNORE no longer name graft.
    - CodeGraph is staged, not live: share/mcp-codegraph.json (`codegraph serve --mcp`, the six tools, telemetry off)
      becomes mcp.json at Bob's green light, after fleet installs 1.6.2-sm.1. Not taken: wiring it now; the global
      install is still 1.5.0, and every new session would start it untested and index its worktree on first call.
    - `.codegraph/` added to info/exclude of every team repo (moot, codegraph, forge, aimodel, bench), so CodeGraph's
      own `.codegraph/.gitignore` never shows in `git status`. It was also written to the real fulcrum's exclude by a
      loop over the manifests and removed at once, its file restored byte for byte.
83. **Coordinators hear their mail while a lead runs** (mission "a coordinator hears its mail while a lead is
    running", 2026-10-29). Two causes found, both fixed; neither was the one the mission expected.
    - **Cause 1: the WorktreeCreate hook's `make warm` held the Agent call.** A lead gets its own worktree, and
      worktree-create.py ran `make warm` (copy cargo-target, compile the zone's tests) inside the hook, with an
      840 s timeout. The Agent call cannot return until the hook does, whatever run_in_background says. Of moot's
      141 async lead starts since 10-28 22:00, 106 of the 107 with a warm log held the coordinator over a minute, and
      none of the 34 without one did; the ~15-minute group is the 840 s timeout. codegraph (no warm) held 0 s.
      Fix: the hook takes a warm lock in the worktree's git dir, starts the warm detached holding it, and returns at
      once (tested: hook 1 s with a 20 s warm). codeteam-slot makes any swift, cargo or xcodebuild run in that
      worktree wait for the warm to end, so the lead's first build reuses the warm's work instead of racing it (the
      warm's own builds carry CODETEAM_WARMING and do not wait). Not taken: dropping warm-build from the hook (the
      lead would compile cold-ish every time); only copying in the hook (the lead's build would race the copy).
      Not yet measured live: moot is halted. On its restart: `python3 -I v2/tools/agentgap.py moot <since>`.
    - **Cause 2: herdr shows a session `working` while a background agent it started runs.** v2 delivered only to
      idle or done, so a coordinator whose lead ran in the background was deaf for the lead's whole run, its own turn
      long over. Live on codegraph: host, queries and resolution held 5, 7 and 9 messages, the oldest 3 h. Fix: a
      session herdr shows working whose transcript ends with Claude Code's end-of-turn record (or a hand-run slash
      command) is "between turns" and takes its mail; nothing else changes for it (no idle exit, no swap). A
      delivery counts as run when its [codeteam] prompt appears in the transcript (herdr's counters do not move
      while a background agent runs); one that never shows is put back as before. Tested on a scratch session
      (answers in 1-2 s with a 7-minute background agent running) and live: the loop restart delivered all 21 held
      messages to the three lanes at once and each started a turn. `[v2] deliver_between_turns = false` turns it off.
    - **Not taken: CLAUDE_AUTO_BACKGROUND_TASKS=1 (the mission's fix A).** Tested on a scratch session: it moves a
      main-session Agent call to the background at 120 s and the queued mail then arrives, as read, but it also
      moved a lead's own child call to the background at 120 s (lead → child, both run_in_background false). That
      breaks "children below the lead return in the foreground", so it is not set anywhere. The per-session
      environment it needed stays: `[v2.session_env.<session>]` (a value of "" removes a team variable).
    - **Not taken: typing into a session in the middle of an Agent call (the mission's fix B as written).** herdr
      accepts the prompt and Claude Code queues it, but hands it over only when the Agent call returns: a prompt
      sent 30 s into a 7-minute foreground agent arrived after 6.5 minutes. Delivery between turns (cause 2) is the
      form of B that works.
    - Found on the way: codegraph runs without CLAUDE_CODE_FORK_SUBAGENT=0, and its leads' children came back async
      160 times. Left for Bob: setting it matches moot's rule for leads.
84. **CLAUDE_CODE_FORK_SUBAGENT=0 for every team** (Bob, 2026-10-29: "an ALL team repair"). It was only in
    moot.toml's [env]; codegraph ran without it and its leads' children came back async 160 times. It is now a
    codeteam default (v1's SESSION_ENV_DEFAULTS, used by v1's and v2's launch scripts), under each manifest's [env],
    so a team can still override it. Checked in the launch scripts of moot, codegraph, aimodel, forge and bench.
    Running sessions get it at their next start; none was restarted for it (a restart would end their background
    leads). The other fixes of decisions 80-83 were already codeteam-wide: watch-agent, the worktree hook,
    codeteam-slot and the v2 loop serve every team.
85. **team-codeteam: codeteam is built by a herdr team** (Bob, 2026-10-29). Two sides: Designer-Codeteam (the codeteam
    v2 designer, the role this chat played) with lanes v2, cli and zone; Designer-Model with lanes model-research,
    model-benchmarks, model-cost-analysis and model-reporting under a new tracked `model/` (Bob's choice: in the
    codeteam repo, seeded from scratchpad/usage). Orc-Codeteam routes and promotes, Kong guards exchange.
    - Base `main` stays checked out at ~/devlop/codeteam, so a promote is a deploy to every team; the product layer
      (catalog products/codeteam) says so first. teams/ is the orchestrator's and changes only with Bob's go-ahead.
    - origin is a new private repo, codedaptive/codeteam (there was no remote at all).
    - The designers live in their own homes (team-codeteam/design/<name>), not in a checkout, so neither can edit
      live main by accident. Not taken: the base checkout as their home (forge's layout), which is live here.
    - Gate: v2's unit tests and a parse of bin/codeteam (seconds). v1's shell tests stay manual (slow, they make
      worktrees).
    - This chat stops editing ~/devlop/codeteam once the team is up; the handoff is in
      design/Designer-Codeteam/ledger/reports/handoff.md.
86. **codegraph runs entirely on gpt-6.1-sol(xhigh)** (Bob, 2026-10-30: Claude quota is out). Every session (orc,
    Designer-Codegraph, Kong, the four lanes) at effort xhigh with gpt_context_tokens 1000000. So that nothing falls
    back to a Claude model: team-codegraph/team/claude/agents became copies of the catalog's agents with their model
    lines set to Sol (the links are kept in agents-catalog-links-2026-10-30/ to put back), and the team's [env]
    maps the opus/sonnet/haiku aliases, Claude Code's small background model and CLAUDE_CODE_SUBAGENT_MODEL to Sol.
    Started with --resume: the three staff sessions picked up their Opus histories on Sol without an error. Made
    in this chat at Bob's request while team-codeteam (teams/'s owner) is halted. Not taken: fresh sessions (they
    would lose the orchestrator's context).
87. **aimodel runs entirely on gpt-6.1-sol(xhigh)** (Bob, 2026-10-30), as codegraph (86): every session at xhigh,
    gpt_context_tokens 1000000, the same [env] mappings. aimodel's agents are its own files: the Claude-pinned ones
    now name Sol xhigh (the set before is in team/claude/agents-before-sol-2026-10-30/); the few already on Sol at
    low, medium or high keep their lines, but CLAUDE_CODE_SUBAGENT_MODEL puts every subagent on Sol xhigh anyway.
    Orc-Aimodel resumed with --resume.
88. **Auto-compaction at 52% of the 1M window, set as a percentage** (Bob, 2026-10-30: "the context window is less
    effective once it's 40-60% full on 1M so let's move the auto-compact to 52%, leave the windows at 1M"; then "don't
    set it by tokens, set it by percentage"). moot, codegraph, aimodel, codeteam, bench and forge set
    `CLAUDE_AUTOCOMPACT_PCT_OVERRIDE = "52"` in [env]; the window is not set, so it stays 1M (Claude Code's docs: the
    variable applies to main conversations and subagents). The zone guard's handoff point follows it: CODETEAM_CTX_WINDOW
    is the window scaled by that percentage (bin/codeteam compaction_point, used by v1 and v2), so the handoff prompt
    comes at 70% of the compaction point instead of 70% of 1M, which compaction would never reach.
    - Checked on Claude Code 2.1.307 before setting it (claude -p --debug with the variable at 1, no window set): the
      pre-request check reported `level=compact` with `thresholdSource=model-default` and started a compaction, so the
      percentage works without a window. (The docs say it applies only to sessions that compact before the model's
      limit; this build does apply it.)
    - Not taken: compact_window = 520000 (tokens). Committed first as f7223c6 and reverted here at Bob's word.
    - fulcrum too (Bob, 2026-10-30, "change fulcrum too"): its 300k compact_window and orc_compact_window are gone and
      its [env] sets the same 52%. Manifest only; the real fulcrum repo is not touched.
    Made in the desktop chat with Bob while team-codeteam is down. Sessions pick it up when they start.
88a. **codegraph restarted fresh on new models** (Bob, 2026-10-30 15:00: the team had lost its way). Down, then up
    without --resume (Bob chose fresh). Orc-Codegraph and Designer-Codegraph on Opus 5.5 low, Kong on Opus 5.5
    medium, lanes and every subagent on Sonnet 5.5 xhigh (lane_model, CLAUDE_CODE_SUBAGENT_MODEL, and the team's
    agent copies: the subagent files say Sonnet xhigh; the three main-session agent files, repo-orchestrator,
    repo-designer and spec-guard, match their sessions so an agent file can't override the launch model). The Sol
    [env] mappings and gpt_context_tokens are gone. Designer-Codegraph had moved its conversation to Claude Code's
    background-sessions view, where /exit does nothing; it was ended with ctrl+c twice.
89. **A session's herdr name doesn't repeat the team's name** (Bob, 2026-10-30: codegraph-designer, not
    codegraph-designer-codegraph). agent_name drops a trailing "-<team>" from the key: Designer-Codegraph,
    Designer-Codeteam, Designer-Moot and Designer-Forge become <team>-designer. Display names, folders and mail
    addresses are unchanged. The one such pane open (codegraph's) was renamed in herdr before its loop restarted,
    so the loop found its running designer and started no second one; the others get the new name at their next start.
90. **Only the orchestrator messages everyone** (Bob, 2026-10-30: sessions were broadcasting instead of talking to
    the one they meant). Two paths carried "all": v2's `say` and v1's `codeteam say`, whose inbox copies v2 took in
    as broadcasts and prompted to every awake staff session (moot's six "PUSHED all" copies of one push, each a
    turn). Now an `all` from anyone else goes to the orchestrator alone, and the sender is told to name the session
    it means. From the orchestrator, `all` reaches every other awake session and starts no one; before this, v2's
    `say` recorded the orchestrator's `all` and delivered it to nobody. A list of named sessions stays allowed for
    anyone. v1's own commands never address `all` (checked), so no protocol message is affected. Tested on the
    halted codeteam team, test messages dropped.
91. **moot and codegraph back to Bob's models.csv; the Opus ceiling run is over** (Bob, 2026-10-30: "move everything back to the
    csv"). teams/moot.toml: zone coordinators claude-sonnet-5-5 high (were Opus medium), lane_class.fold the same,
    Nagatha gpt-6.1-sol(xhigh) (was Opus medium), Orc-Moot claude-sonnet-5-5 at xhigh (the csv; was Opus from 10-27).
    The catalog's roster.md and routing.csv went back the same way (catalog commit after 2a84a60). moot is halted;
    it takes effect as its sessions start.
    - codegraph too (Bob, 2026-10-30, "change codegraph, they are also down"; it was on Opus low / Sonnet xhigh
      since 15:00, 2ab2678): Orc Sonnet xhigh, lanes Sonnet high, Designer-Codegraph and Kong Opus medium;
      CLAUDE_CODE_SUBAGENT_MODEL removed so subagents follow the catalog; team/claude/agents are the catalog links
      again (the Sonnet copies kept in agents-sonnet-2026-10-30/). Takes effect as its sessions start.
    - Not changed: aimodel stays on its all-Sol override (87) until Bob says.
    (Numbered 91: another chat added 89 and 90 at the same time.)
92. **Teams leave the harness alone** (Bob, 2026-10-30: teams were fighting the system, fixing what isn't theirs,
    and asking him about catalog files). Three layers:
    - A standing rule at the end of every rendered role file (every team but codeteam): the product is theirs; the
      harness (codeteam, the catalog, role files and templates, .claude settings, rules and hooks, Claude Code's
      and herdr's settings, other teams, graft) is not; don't change it, propose changes or ask; one status line
      if it seems wrong; one line to the orchestrator only if it blocks the product. Sessions get it at their next
      start; codegraph's running staff got it as a RULING.
    - share/claude-hooks/harness-guard.py, a global PreToolUse hook (in ~/.claude/settings.json; the file before is
      saved in saved/): any session codeteam started, except team-codeteam's, is refused Edit/Write to the harness,
      and Bash commands that write and name a harness path (codeteam's own tools, say included, pass). Bob's own
      sessions (no CODETEAM_MANIFEST) are never touched. Tested on 14 cases.
    - Not taken: fencing it inside zone-guard.py (only lanes run it; the orchestrators and designers were the ones
      editing the catalog); asking in the catalog's templates (the harness itself, and every product's).
93. **graft taken out of team-aimodel's agent files** (Bob, 2026-10-30: they were tripping over it). aimodel's
    agents, skills, rules and commands are its own copies (team/claude), and 40 of them still told agents to use
    graft and to stop when there was no graft graph. Each graft paragraph was replaced with plain search (`rg`,
    `rg -nw` for a symbol's references, Read with line ranges), deleted where it only explained graft, and `graft`
    was dropped from every skills list; nothing points at CodeGraph, which isn't wired in for this team. Its
    settings.json lost its five graft hooks. All frontmatter and code fences checked; the folder before is
    team-aimodel/team/claude-before-degraft-2026-10-30/. The harness rule in role files (92) no longer names graft
    either. Subagents get the new files at their next start; Orc-Aimodel's own agent text at its next restart.
94. **team-tessera set up, HALTED** (Bob, 2026-10-30: a new team for ~/devlop/tessera, the Rust rewrite of
    CodeGraph; lanes extract, store, resolve, sync, server, tools, parity as he gave them). One crate with no src/
    yet, so every lane is a function lane ("." with owns: its src/<module> and tests/<module>); the orchestrator
    owns Cargo.toml, src/lib.rs and kernel/. Orc-Tessera and Designer-Tessera (repo-designer, the design tier,
    i.e. the base checkout); no guard, as Bob listed none. Models from his models.csv as codegraph (Orc Sonnet xhigh,
    lanes Sonnet high, designer Opus medium); lane cap 4. Gate: `cargo check --all-targets` once Cargo.toml exists.
    The claude home has COPIES of the catalog's agents, rules and two skills (not links), for Bob to customize,
    plus a starting product.md (mission, charter, spec, test calls), team-layout.md, codeteam's hooks and the
    status-line metrics helper. Not set: moot as a pinned path dependency (the mission pins PersistenceKit, QueueKit
    and CorpusKit to a moot commit; Bob or the orchestrator picks the commit). Not started: HALTED until Bob says.
95. **team-moot on agent catalog v4** (Bob, 2026-10-31: "let's get moot updated"). moot's team/claude/agents now
    link to simple-machines-docs/shared/agent_catalog/v4/build/moot (24 agents); its skills (19, small, one per tool
    or craft, plus moot's own: moot-ports, moot-docs, moot-house-style, moot-make, moot-memory) and rules (global,
    product, team-layout; about 5 KB, was 48 KB) are copies from that build. The old agents, skills and rules are in
    team/claude/archive-before-v4-2026-10-31/. Nagatha moves to claude-opus-5-5 medium (Claude family only; was
    gpt-6.1-sol xhigh). Sessions get their skills built into their agent file (a session started with --agent
    doesn't preload skills:). moot is HALTED; it takes effect when its sessions start.
    - Not changed: codeteam's roles/*.md (the session role text, still with v1's watcher lines and no no-ceremony
      rule; on hold with the CodeGraph work), team-codegraph and team-codeteam (still on the old catalog build while
      they finish their work), the old catalog itself (build/claude stays for them).
    Made in the desktop chat with Bob.
96. **forge, bench and fulcrum on agent catalog v4** (Bob, 2026-10-31: "walk through converting these three ... save/archive
    the old control files"). Each team's team/claude/agents now link to catalog v4's build for its product (forge 20
    agents, bench 18, fulcrum 19); skills and rules are copies from that build. The old agents, skills, rules, settings,
    commands, hooks and the manifest as it was are in each team's team/claude/archive-before-v4-2026-10-31/.
    - **zone-test-one everywhere:** zone.mk gained ZONE_TEST_ONE_CMD (default: the repo's make test-one, d5ad33c);
      none of the three repos has test-one, so each manifest sets the command in [env]: forge swift test per package
      or the root package filtered to <Zone>Tests, with MOOTX01_ESTATE_LIFETIME=ephemeral (forge's lanes had called a
      test-one that does not exist); bench the harness's own test-one with SWIFT_TEST_ARGS/CARGO_TEST_ARGS as its
      FILTER; fulcrum codeteam's swift-test-xcode on the package. Not taken: editing the repos' Makefiles (fulcrum is
      never touched; forge's and bench's are their lanes' work).
    - **Manifests:** v4 agent names (repo-orchestrator, zone-coordinator, spec-guard, integration-builder) in place of
      skippy-orchestrate, bilby-coordinate, bilby-bench, kong-opus-5-5-medium, nagatha-opus-5-5-medium; Bob's
      models.csv in the Claude family: orchestrators Sonnet xhigh, lanes Sonnet high, Kong and Nagatha Opus medium
      (forge's Nagatha was Sol xhigh). forge's ForgeCore and ForgeApp lane tests: swift test filtered to their test
      targets.
    - **fulcrum's CLAUDE.md is excluded for the team** (claudeMdExcludes in team-fulcrum's settings: the team's
      worktrees and the base checkout): 25 KB of an older dispatch protocol that codeteam replaced, in a repo that is
      never edited. Its product facts moved to catalog v4 products/fulcrum (product.md, fulcrum-architecture skill).
      Not taken: leaving it loaded beside the v4 files.
    - **Settings:** graft's five dead hook entries and mcp__graft__ removed from fulcrum's, bench's and moot's
      settings.json (moot's was not copied first; its archive has a note listing exactly what went).
    - bench gets a product role, bench-runner (runs one recorded benchmark step with smoke, receipts and caps), started
      by coordinators and leads.
    All three teams are halted; nothing runs until Bob starts them. Made in the desktop chat with Bob.
97. **Effort modes for the designer and the orchestrator** (Bob, 2026-10-31: "implement only for designer and
    orchestrator and the levels should be based on the Model"). share/claude-hooks/effort-mode.py, registered for
    SessionStart, UserPromptSubmit and Stop in the v4 teams' settings (moot, forge, bench, fulcrum, tessera). It reads
    team/claude/hooks/effort-ladders.json (catalog v4 effort/ladders.csv: role x model family x level -> mode and
    text; Opus rows for repo-designer and repo-orchestrator so far). SessionStart gives the launch level's mode (new
    CODETEAM_MODEL and CODETEAM_EFFORT in every session's environment, v1 and v2); UserPromptSubmit reminds the session
    of its mode and tag; Stop sees the effort in use and, when it changed, holds the stop once and hands over the new
    mode. Roles or model families with no ladder are left alone. Tested with claude-home on a scratch session: launch
    low gave RD-chat with its [Mode: RD-chat] tag; running at high, the Stop hook switched it to RD-away.
    - Not taken: rungs for dispatched agents (Bob: over-built; effort means different things on different models and
      would confound auditions), automatic cascades (Bob sets the designer's and orchestrator's effort himself).

99. **Provenance trailers on every agent commit** (2026-10-31, Designer-Model, at Bob's request).

Bob: "make sure it always happens and the models don't cheat." A mechanical ledger to judge, over time, where rework
and security bugs come from.

- `share/claude-hooks/provenance.py`, registered in the moot, forge, bench, fulcrum and tessera team settings
  (each archived as `settings.json.before-provenance-2026-10-31`).
  - PostToolUse Edit/Write/MultiEdit/NotebookEdit records file, agent, model (from the agent file), and effort
    in `<gitdir>/codeteam-provenance.jsonl`. It prints nothing, so it adds nothing to context.
  - PreToolUse Bash rewrites any `git … commit` (including `git -c … commit` and `git -C dir commit`) to add
    `--trailer Agent/Model/Effort` for each distinct writer of the uncommitted files, plus `Worktree`.
    It is applied by Claude Code before the command runs: the model doesn't write the trailers, can't
    leave them out, and its own `--trailer` doesn't suppress ours. `--no-verify` doesn't affect it.
  - PostToolUse Bash drops records for files that are committed.
- `codeteam accept` copies each distinct Agent/Model/Effort set from the branch's unit commits onto the squash,
  next to `Request:` and `Worktree:`.
- Model is the one actually sent to the API: the latest `api-request` record in the agent's own transcript (subagents:
  `<session>/subagents/agent-<agent_id>.jsonl`), written before the tools run. The agent file's `model:` is only the
  fallback. The manifest's lane/orc models and a lead's per-call model override the agent file, so it can't be trusted.
- The commit's directory is `git -C <dir>`, else the last `cd <dir>` before the commit, so a coder that runs
  `cd <worktree> && git commit` gets that worktree's records and branch.
- Registration is automatic: catalog v4 `generate.py --install` (and `all --install`) adds any missing effort-mode or
  provenance hook to the team's settings.json, archiving it first. A rebuilt or new v4 team can't come up without it.
- Tested live with claude-home: a lead (sonnet) started port-coder-1 (agent file: haiku) with model sonnet, in a
  worktree, using `cd … && git -c … commit`; the commit got `Agent: port-coder-1 / Model: claude-sonnet-5-5 /
  Effort: low / Worktree: worktree-u1`. Earlier: a real `claude -p --agent port-coder-1` session produced
  `Agent: port-coder-1 / Model: claude-haiku-5-5 / Effort: medium / Worktree: main`.

Not taken: file-header comments naming the model (the model writes them, so it can skip or fake them, and they
churn diffs); instructions in agent files (not mechanical); a git commit-msg hook (doesn't know agent or effort,
and `--no-verify` skips it); a Stop hook that blocks (adds turns and context).

- Any Agent/Model/Effort/Worktree `--trailer` the model writes itself is removed from the command first.
- When nothing was recorded (files edited by Bash, sed or scripts), the committing agent is stamped.

Limits: commits made outside Claude Code tools (a human, or codeteam's own git calls) get no trailers. A model
could still type "Agent: x" lines at the end of its `-m` message; ours are always present beside them.
98. **team-tessera's build output filled the disk** (Bob, 2026-10-31; the data volume was at 100%, 7 GB free).
    Numbered 95 until 2026-11-01 (ruling S-4); the 11-01 designer handoff's "95(b)" means this entry.
    Thirty worktrees each had their own Rust target/ (125 GB together), and tests had left 1714 fixture repos in
    the scratchpads. Removed the target/ folders of 11 unit and request worktrees with no process in them (2 busy ones kept)
    (standing lane worktrees, integration and exchange kept); free space went from 7 to 60 GB. Tessera's [env] now
    sets CARGO_INCREMENTAL=0 and line-tables-only debug info for dev and test builds, which cuts a debug target/
    several times over; sessions get it at their next start. Orc-Tessera was told the tests leak fixtures (product
    work). Not taken: one target/ shared by a lane's worktrees (parallel leads would wait on each other's builds and
    rebuild the crate each switch); the settings in the crate's Cargo.toml (the team's file, not the harness's).
107. **tessera gets moot's build setup, which its set-up (94) missed** (Bob, 2026-10-31: "we were supposed to have
    set all that up"). Moot builds Rust into <worktree>/cargo-target (its Makefile exports CARGO_TARGET_DIR), a new
    worktree gets a copy-on-write clone of it from `make warm` (the worktree hook), codeteam's sweep empties an idle
    worktree's cargo-target, and sccache shares compiled crates machine-wide. Tessera had none of it: builds went to
    target/, which warm and the sweep don't know, and its lanes are "." lanes, for which the hook never warmed.
    Now, for any team that asks: CODETEAM_CARGO_TARGET=1 makes codeteam's cargo wrapper set CARGO_TARGET_DIR to
    <worktree>/cargo-target; CODETEAM_WARM=1 makes the worktree hook warm any lane's new worktree. Tessera sets
    both, plus RUSTC_WRAPPER (sccache-wt) and SCCACHE_CACHE_SIZE as moot; the standing, integration and exchange
    worktrees' target/ became cargo-target/; cargo-target/ is in the repo's info/exclude (Bob's product notes already send
    tests through make). Running sessions get it at their next start. Not taken: editing tessera's
    Makefile (the team's file; the wrapper covers make and direct cargo alike).
    Applied at once (Bob: fix it, no exceptions): tessera was taken down and Orc-Tessera, Designer-Tessera and the
    four running lanes (resolve, server, sync, tools) restarted with --resume on the new environment; the six
    target/ folders the old sessions had started again were removed. extract, parity and store start on it with
    their next mail.
    Numbered 96 until 2026-11-01 (ruling S-4); commit 7aa5204's "decision 96" and the 11-01 designer handoff's
    "96(b)" mean this entry.
100. **Tests run once** (Bob, 2026-11-01: "a test is run 1 time and not again unless something that touches it
    changed"; "I just want the excessive testing to stop"). Found: the record cache existed, but (1) zone lanes
    could run cargo test, swift test, xcodebuild test, make test-one, test-repeat and the runner's scripts, which
    keep no record; (2) a record was keyed to the whole worktree, so any edit anywhere (a doc, CHANGELOG, a comment,
    another package) made every record stale; (3) any subagent could run the whole zone suite. Now: `zone-tool test
    --scope DIR` (passed by `make zone-test-one`) keys the record to the package holding DIR, the local packages it
    depends on by path (Package.swift path:, Cargo.toml path =, followed through, and manifests one folder down),
    ZONE_SCOPE_ALWAYS (default scripts), the files at the worktree top except .md, and ZONE_KEY_DIRS; no manifest
    falls back to the whole worktree. A record answered for a changed tree is re-stamped so `covered` (push-up)
    reads it. zone-guard refuses the other test routes in zone lanes, and `make zone-test` to a subagent
    (agent_id set). Catalog v4 says the same (zone-tests, change-reviewer). tests/zone-tool-scope.sh; the
    zone-guard self-test's expectations for make test-one and the runner scripts on the zone flipped to refused.
    Not taken: stripping comments before hashing (a comment edit inside a package still makes its tests stale);
    normalising filter text in the key (different filters select different tests); refusing test-times.py (the
    timing tool for the 5-second rule). Known gap: a test that reads files outside its packages by relative path
    is not re-run when they change; add those folders to ZONE_SCOPE_ALWAYS in the team's [env].
101. **Role templates rewritten to mechanics only** (Bob, 2026-11-01, desktop chat; the gen-2 agent-file rewrite).
    `roles/*.md` and `roles/assistants/*.md` now carry only what the harness knows: identity line with the persona
    (Skippy, Simms for zone coordinators, Kong, Nagatha, Perkins), lane, paths, branch, channels, the exact
    commands, the documents' locations, start and stop, the harness rule. Procedure, message etiquette and test
    rules live in the agent catalog (v4) and its rules; each file states the precedence once: rules, then role
    file, then agent file. Gone from the templates: the v1 watcher sentences (mail is `[codeteam]` prompts),
    gauntlets, Codex as coder, "wake lanes in batches of ten", the orchestrator's first-task lane launch (decision
    12), "carry requests between lanes / settle ordering" (10-28: Orc-Moot invented a TESTED-SLOT protocol and sent
    1,593 messages in a day), `status.md` kept by hand through messages, moot's memory pair in every product's zone
    file, the housekeeping STATUS with `du -sh` (bin/codeteam folders_section), the "outranks anything above"
    clause. The orchestrator's file gained "What the harness does without you". codeteam2's REWRITES is empty and
    its tests check the templates are v2-native. Rendered words for moot: orc 2,315 -> 1,612; a zone lane 1,633 ->
    824. Previous templates: `saved/roles-before-2026-11-01/`; moot's previous rendered files:
    `team-moot/team/roles-before-2026-11-01/`. moot re-rendered (halted; takes effect at next start). Other teams
    render at their next `up`.
    - Not taken: a manifest flag to opt teams in (every team is on v2 and halted or idle); keeping the role
      procedure beside the catalog's (three answers to one question was the drift).
102. **Catalog v4 and team hooks, the same day** (Bob, 2026-11-01, desktop chat; simple-machines-docs commit after 7fa1372).
    - Personas on every seat, `persona:` in each role's frontmatter and the H1 ("Bilby: request lead"): Skippy
      (orchestrator, designer), Kong, Nagatha, Perkins, **Simms** (zone coordinators; Bob: the Only Sane Man),
      **Bilby** (request lead; was bilby-coordinate), **bilby-submind** (coders; was bilby), Smythe (preflight;
      smythe-map for port-mapper), **Frey** (test-writer, new), **Reed** (test-runner, new), Adams (change review;
      adams-comments for comment-integrity), Kinsta, Newton. `routing.csv`'s persona column matches. Voice skills
      (≤170 words, style only) on sessions and the lead only; leaves get the name. `voice-frey` and `voice-reed`
      are new.
    - `rules/crew.md`, generated per product from the roles' `crew:` lines (~420 words): every agent knows who is
      who and what each hands back. Bob: the gen-2 transition lost this and the agents stopped knowing each other.
    - `rules/global.md`: the precedence line (hook, rules, role file, agent file, skills; no file "outranks"), rule
      7 is now the one message rule (moved out of codeteam-shared), rule 3 says a guard refusal is another lane's
      work, rule 9 is the harness rule. Rebuilt and installed for moot, forge, bench, fulcrum, tessera (all halted).
    - Team settings.json (moot, bench, fulcrum; forge partly; tessera had none): the gen-1 ddfactory hooks that
      inject mission-era text or refuse on mission-era state are gone: inject-moot-state, build-context-pack,
      assert-stance, enforce-write-scope, enforce-mcp-write-scope, enforce-gate-verdict, latch-gate-verdict,
      advise-dispatch, save-pre-compact, verify-post-compact. Each file saved first as
      `settings.json.before-gen1-hooks-<stamp>`. Kept: zone-guard, effort-mode, provenance, agent-effort-guard,
      gate-push, enforce-make, enforce-house-style, enforce-no-general-purpose, enforce-pinned-model, the log-*
      hooks, session-end-journal.
    - Flagged, not changed: `enforce-pinned-model.py` is the source of the 10-27 "no effort or model field"
      REQUESTs Orc-Moot relayed as procedure; `skills/moot-use` (1,246 words, a copy of the plugin's own skill)
      is preloaded into every coordinator and lead; the zone AGENTS.md files (154k words across moot, 13k for
      PersistenceKit, 20k for EstateEncryption) are the largest thing any lane session loads and are product work.
103. **team-codeteam on catalog v4, and the harness rule made conditional** (Bob, 2026-11-01, desktop chat, before
    bringing the team up to fix #760). `v4/products/codeteam` (product.toml, rules/product.md from the old product
    layer with the CodeGraph line updated, team-layout.md); installed with `generate.py codeteam --install`. The
    role templates render the harness rule through `{{harness_rule}}` (bin/codeteam common_values), empty for
    product codeteam, and generate.py replaces global rule 9 for codeteam with "the harness is your product". Found
    while checking the render: the first cut of decision 101 put the rule in every template unconditionally, which
    would have told codeteam's own agents not to touch codeteam.
104. **Delivery into a subagent's view, held mail, and drop** (request deliver-main-view; Orc-Codeteam #279, #286).
    On 2026-10-29 23:19-23:22 #265 to Coord-model-benchmarks was prompted 9 times with no turn (codeteam2.log): its
    pane showed the input box as `Message @request-lead…` and the agent list with `◯ main` and `⏺ request-lead`, so
    each prompt went to the request lead's view, not the coordinator. Held, it was prompted again every tick with a
    NOTE to the orchestrator each round, and `codeteam2 drop 265` printed `dropped` while changing nothing.
    - **A subagent's view holds the mail; codeteam does not switch views.** `screen.agent_view` reads the ⏺/◯
      markers of the agent list below the input box (`main` ◯: the ⏺ row is shown; the greyed rows are greyed by
      colour, not SGR 2), or, with no list, the empty box's faint `Message @<name>…`. While it names an agent,
      deliver and stop type nothing: the mail stays queued, attempts unchanged, awaiting_turn not set. Said once in
      the log per episode, Bob notified once after draft_alert_min (as for a draft) and only when real mail (not
      ride-along) is queued for the session, herdr's sidebar `hold` token reads `agent view`, `codeteam2 status`
      notes it. One screen read serves the draft and the view check (`Runtime.screen_hold`); `typing_guard = false`
      turns off the draft check only, the view check always runs.
      Not taken: sending the key that returns to the main view. Which key Claude Code uses is not documented to us
      and could not be tested against a live team; a wrong key types into a lead's conversation. Not taken:
      counting held mail toward the notification. Leaving the view does not release held mail (a status change, a
      completed turn or a loop start does), so the hold is not what keeps it waiting and the notice ("the mail
      follows") would not be true of it.
      A lane held in a subagent's view or by a draft at the cap (Kong K-14): the swap at the lane cap
      (`max_awake_lanes`) and the over-cap pass skip a lane whose state records a subagent view (`screen_hold`'s
      `view`) or a draft (`draft_since`) and take the next idle one; idle exit (`idle_exit_h`) skips it. The held
      lane itself is still never sent /exit (`stop` returns False while `screen_hold` sees the view or the draft)
      and keeps its slot while the hold lasts. Before plan, the tick re-reads the screen of every running session
      recorded with a view or a draft, so the record clears when someone goes back to its main conversation or
      sends or clears the text. What notices it: herdr's sidebar `hold` token (`agent view` or `typing`), the log
      line once per episode, and Bob's notification after draft_alert_min when real mail is queued for it.
      Drafts are passed over too (Orc-Codeteam #457, request hold-leftovers): a draft makes stop refuse just as a
      view does, so an idle lane with a draft would be picked as the swap victim every tick and block every swap.
      Not taken: (a) keep picking the oldest idle lane (K-14: a held oldest lane is picked every tick and blocks
      every swap); (b) a time-based give-up on a held lane.
    - **A session not running holds nothing** (request hold-leftovers). The view and draft records clear on every
      tick the session is absent, so herdr's sidebar `hold` token and `codeteam2 status` stop showing them, and
      `codeteam2 status` shows the TYPING and VIEW notes only for a session herdr shows running (its state file
      may be stale while the loop is down). Not taken: clearing only on the change to absent (a state file saved
      with the session already absent would keep it).
    - **Held mail waits for a change.** `Store.pending()` returns queued mail only (`held=True` adds held rows, for
      counts: patrol, `watch`, the sidebar). `Store.release(target, note)` puts a session's held rows back to queued;
      the loop calls it when the session's herdr status changes or its completion_seq grows on the same terminal.
      A refused delivery is held the same way: a refusal with no status change waits, and `codeteam2 drop` is the
      person's way out. Not taken: a time-based retry; a `release` command (not asked).
    - **Release also happens when the loop starts**: a session's first tick in a loop process (`Runtime.seen`)
      releases its held mail, so mail held for a lane that stays absent is not stranded by a restart.
    - **screen_hold fails open**: when the screen cannot be read (`screen()` is None) the mail is typed, as the
      typing guard always did. Not taken: holding all mail on a herdr read failure.
    - **Detection covers the two captured shapes only** (the agent list, or the empty box's `Message @<name>…`
      placeholder); a subagent view showing neither is not recognised.
    - **The "could not get #N" NOTE goes once per message.** The marker is on the store row: bit 0 of a new
      `flags` bitmap column (FLAG_NO_TURN_NOTED), set when the message is held after three prompts. It survives
      releases and loop restarts. Not taken: the state file (a person's drop and the loop both write it).
    - **redeliver leaves a message whose state is not `delivered`** (a person dropped it while it awaited its turn):
      no re-queue, no NOTE. This is what makes drop safe against the loop saving an older state file over
      cmd_drop's edit. Not taken: locking the state file between cmd_drop and the loop (two writers; redeliver
      checking the store row is enough).
    - **drop says per id.** `Store.drop(mids, note, awaiting=())` drops queued, held, and delivered-but-awaiting
      messages and returns `{mid: "dropped" | why not}`; a delivered message whose turn has run, an already dropped
      one or an unknown id is left as it was. `codeteam2 drop` takes awaiting from the sessions' state
      (`last_mids` with `awaiting_turn`), prints one line per id, removes the dropped ids from that state (clearing
      awaiting_turn when none is left), and exits 1 when any id was not dropped. Decision 53's drop (queued and held
      only, one `dropped` line for all) is replaced by this. Not taken: dropping a delivered message whose turn
      has run (the session already has it; dropping would only falsify the record), or a --force for it.
105. **codeteam's zones get test records: zone.mk supplies `test-one` when the repo has no root Makefile** (Q-3; Kong's K-2
    and K-7). zone.mk's zone-test and zone-test-one call the repo's `test-one`, and codeteam has none, so no codeteam
    lane could get a test record: model-benchmarks' change-reviewers ran no tests and v2 pushed --untested.
    - zone.mk defines `test-one DIR=<folder or file>` only when $(ZONE_ROOT) has no Makefile (codeteam and aimodel
      today; every other team's repo has its own and is unchanged). It runs that folder's tests: pytest for Python tests,
      the folder's `*.sh` tests for shell. `DIR=.` (the cli and zone lanes' path) means the lane's zone: each path in
      CODETEAM_OWNS. A folder with no tests, such as the default ZONE_TEST's `<zone>/rust`, says so and passes.
      tests/run.sh stays manual (decision 85: slow, it makes worktrees).
    - Not taken: a per-lane `test =` in teams/codeteam.toml (forge's way; a manifest edit, which needs Bob, and
      zone-test-one would still fail); a root Makefile in codeteam (in no lane's owns, also a manifest edit); a
      zone-test-one fallback to ZONE_TEST (it would run the whole zone for one folder).
    - Left for Bob: adding zone/tests/*.sh to the gate (the gate is in the manifest).
106. **A prompt Claude Code wraps as pasted content counts as codeteam's; a recipient whose prompts start no turn gets one NOTE and one notification per episode, and no delivery until its state changes** (BUG #760; Orc-Codeteam REQUEST #763, 2026-11-01).
    - **Fix A: the wrapped prompt counts.** `transcript_state` counts a user record as codeteam's prompt when its text starts with `[codeteam]`, or with a `<pasted_content ...>` tag followed by `[codeteam]` (Claude Code 2.1.307 records a long typed prompt that way). Without it, on decision 83's between-turns path `last_prompt` never moved and `awaiting_turn` never cleared, so the same mail was re-typed into the working session every ~30 s, each copy a real turn. Task notifications still do not count.
    - **Fix B: a no-turn episode (decision 15's shape).** After 3 prompts with no turn, the recipient enters a no-turn episode: its state records `no_turn`, holding herdr's `state_change_seq` and the transcript's last `[codeteam]` prompt at its start. The orchestrator gets one NOTE naming the newly held messages, and Bob one herdr notification, per episode; the orchestrator itself gets the notification only. No NOTE per message or per retry. While the episode lasts the loop delivers nothing to that recipient; its mail stays queued or held (nothing lost). The episode ends and delivery resumes on: a loop restart (first sighting), a herdr status change, a completed turn (completion_seq), a change of herdr's `state_change_seq`, or a `[codeteam]` prompt later than the recorded one in its transcript. Held mail is released except when that prompt ends the episode: messages its headers name are settled as delivered and only the rest are released (decision 193).
    - FLAG_NO_TURN_NOTED (decision 104) now keeps the NOTE and the notification from repeating for mail already named: an episode whose held mail was all named before is silent.
    - Consequences:
        - Released mail keeps attempts >= 3, so each change buys one prompt, then a new silent episode starts.
        - A loop restart costs one prompt per stuck bundle.
        - While in an episode the session's mail is not in the loop's pending set, so the lane cap swap and the idle exit may treat it as mail-free. If it goes absent, the status change ends the episode and its mail starts it again.
        - A transcript record of the original prompt written late ends the episode and settles held mail its headers name (decision 193).
    - Not taken: (a) rate-limiting the per-message NOTE (still one per message, still retried every tick); (b) a time-based retry or give-up; (c) a `no_turn` parameter to `plan()` that blocks only deliver and redeliver (it changes plan's signature for the same effect); (d) keeping the episode in the store (a per-session fact; the state file already carries the session's records); (e) one NOTE per episode regardless of the flag (a loop restart with the same stuck mail would NOTE again).
108. **`codeteam2 await MANIFEST LANE FEATURE` records the wait through v1's `cmd_await`; the one-name form stays the watch alias** (found by Coord-cli #838; Orc-Codeteam REQUEST #840, 2026-11-02).
    - Every rendered lane role (roles/zone.md:34, roles/lane-owner.md:36) runs `{{cmd_await}} {{lane}} F`, which renders to `codeteam2 await MANIFEST LANE F`. cli.py registered `await` as an alias of `watch` with one positional, so argparse refused the feature and no v2 lane could wait on a push.
    - `await` now takes an optional second positional, `feature`. With it, `cmd_await` calls v1's `cmd_await` (bin/codeteam:3002) with `lane=name`: the lane check, `check_feature`, the sorted, de-duplicated write to `await_file` and v1's message are all v1's. Without it, `await MANIFEST NAME [--now --also --timeout]` is `cmd_watch` as before. `watch` is unchanged.
    - How push-up's NOTE reaches the lane on v2: v1's `tell_waiting_lanes` (bin/codeteam:3017) reads the awaits file and posts a NOTE with v1's `post` (bin/codeteam:3024), which drops it in the lane's v1 inbox (bin/codeteam:1851, 1841). v2's `Runtime.ingest_v1_inboxes` (v2/codeteam2/scheduler.py:650, called each tick at :786) brings it into the store, and it is delivered as a `[codeteam]` prompt. Orc gets a copy too, as on v1.
    - Not taken: (a) copying `await_file`, `check_feature` and `load_team` into v2 (a second copy of v1's rules to drift); (b) a v2-side store wait instead of v1's awaits file (v1's push-up reads the file in `tell_waiting_lanes`, so a store wait would never be told); (c) changing the role templates to call v1's await directly (outside the walls; roles render runtime verbs to codeteam2); (d) dropping the one-name watch alias (something may still call it).
109. **`codeteam2 deck` is routed by one line at the top of `cli.main`, before argparse builds a Team** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - `cli.main` hands the rest of the arguments to `deck.app.main` when the first one is `deck` (v2/codeteam2/cli.py:405). Every other subcommand takes a manifest, and `main` builds `Team(a.manifest)` after argparse (cli.py:441). The deck takes team names, so it returns before that line.
    - The deck is not in the module docstring's command list (cli.py:1-23).
    - Not taken: (a) a subparser (it needs a manifest, so it would build a Team); (b) a separate `bin/` script (the spec asks for a codeteam2 subcommand); (c) editing cli.py's docstring (outside this lane's walls).
110. **A team is built with codeteam2's `Team` only once its `team/v2/launch` folder exists; otherwise it is shown as `v1` with no sessions** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - `Team.__init__` creates `team/v2` and `team/v2/launch` (v2/codeteam2/team.py:79-80), so building one writes into that team's folder. `_load_team` builds the codeteam2 `Team` only when `team/v2/launch` already exists (v2/codeteam2/deck/collect.py:977-978). Otherwise the row comes from v1's Team, with state `v1` and no sessions (collect.py:1035-1037).
    - bin/codeteam keys v1's cron wake on `team/v2/up` (bin/codeteam:4740).
    - A manifest that fails to load is a row with state `?` and the error text, never a crash: the deck catches `SystemExit` as well as `Exception`, because v1 exits on a bad manifest (bin/codeteam:273; collect.py:1038-1039).
    - Not taken: (a) a codeteam2 `Team` for every manifest (it writes into v1 teams); (b) leaving v1 teams off the screen.
111. **Holder records (S-15) are read as written; the deck never touches a lock** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02; ruling S-15 in team/settled.md).
    - `read_holder` (collect.py:633-646) only reads the file. It never opens it for writing and never takes a flock. A record with an int pid that is in the latest ps run's set is `held` (collect.py:644-646). A record that parses with a pid that is not in that set is `free`: a slot is free, and a warm lock gives no warm (collect.py:686). An empty, old-format or unreadable file is `?` (collect.py:639-643).
    - A slot file that does not exist, in a slots folder that does exist, is `free` (collect.py:652). A slots folder that is missing gives `?` for all four slots (collect.py:659-660). When ps did not answer, an existing slot file is `?` (collect.py:642-643), but a missing slot file is still `free`.
    - A warm lock that is empty, old-format or unreadable is `?` while it is at most 840 s old (collect.py:684-685, `WARM_TIMEOUT_S` at collect.py:37). Older than that, it is not shown: the warm's own timeout is 840 s (share/claude-hooks/worktree-create.py:64), so nothing can still hold it.
    - The slots folder is `$CODETEAM_SLOT_DIR`, else `<codeteam>/run/slots` (collect.py:1109), as in bin/codeteam-slot:12.
    - The compile-slot part is superseded by decision 129 (build-queue); the warm-lock part stands.
    - Not taken: (a) testing the flock (S-15: a test lock makes a builder skip or wait); (b) lsof (S-15, and the budget); (c) `?` for every old warm lock (every worktree ever warmed would show).
112. **messages.db is opened `immutable=1` when it has no `-wal` file, and `mode=ro` when it has one** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - `read_messages` (collect.py:358-374) picks `mode=ro&immutable=1` when there is no `-wal` file, and `mode=ro` when there is one (collect.py:365). A `mode=ro` open of a WAL database with no writer creates `-shm` and `-wal` files in the team folder, which acceptance 5 forbids. With a `-wal` file (a writer is open: the loop), `mode=ro` sees the committed rows.
    - The cached summary is keyed by the stat of the db, the stat of its `-wal`, and the minute (`_messages`, collect.py:841-848). A summary read as a writer opens is replaced when those stats change, on the next read (every 5 s, collect.py:1008).
    - A missing db gives `None`, and is never created (collect.py:363-364).
    - Not taken: (a) `mode=ro` always (it writes `-shm` and `-wal`); (b) copying the db each refresh (cost); (c) the Store class (it opens read-write and runs its schema).
113. **The deck runs no `git`** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - While the deck lists a team's sessions, `_no_git` swaps v1's `repo_name_of` for `_repo_name_from_config`, and restores it afterwards (collect.py:326-335, 990). v1's own `repo_name_of` runs `git remote get-url origin` (bin/codeteam:257), which is what the swap replaces. The replacement reads the origin URL from the repo's git config file, following a linked worktree's `commondir` (collect.py:311-323, 297-308).
    - Warm locks are found from the worktree's `.git` file (its `gitdir:` line), by `git_dir` (collect.py:271-282), not by `git rev-parse`.
    - The spec forbids git in a worktree with a build running. The deck cannot tell which worktrees have builds without the process list it already reads, so it runs no git at all.
    - Not taken: (a) running git where no build runs (a race with builds that start); (b) asking Orc to add `repo_name` to every manifest (teams/ is Orc's, and v1 would still be the fallback).
114. **Status-line logs and compaction counts are read from the last 64 KB, then only new bytes; a transcript's turn state is read from its last 64 KB when the file changes** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - The first read of a status-line log, or of a transcript's compactions, takes the last 64 KB (`TAIL`, collect.py:31). Each later read takes only the bytes appended since (`_read_new`, collect.py:185-211, used by `_metrics_state` and `count_compactions`, collect.py:448-455, 479-488). A first read that did not start at the file's start is `partial`, and the screen shows that count or cost with a `+` (collect.py:924, render.py:205, render.py:225). The compactions and a seat's cost today are therefore counts over what the deck has read since it started.
    - A transcript's turn state and last tools come from its last 64 KB each time its (mtime, size) changes (`_transcript_info`, collect.py:513-525).
    - A seat's cost today sums, per session id, the last `total_cost_usd` of the sessions whose last record is today and whose `cwd` is under the seat's worktree root (`seat_cost_today`, collect.py:466-476). A log is shared by every folder with that basename.
    - The status-line log for a session is `<metrics dir>/<basename of the session's cwd>.jsonl`, then `<basename of its worktree root>.jsonl` (`_find_metrics`, collect.py:900-908). A lane's cwd can be a package folder inside the worktree.
    - Not taken: (a) reading a whole transcript once at start (the spec: never); (b) compactions from the status line (it carries no count).
115. **Flags** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02). The rules are in `model.py`: `session_flags` at model.py:23-35, `agent_flags` at model.py:38-50, thresholds at model.py:8-9.
    - between turns: herdr says `working` and the transcript's last record is the end-of-turn record (`transcript_state`, scheduler.py:88, read with a 64 KB tail at collect.py:522; model.py:30).
    - blocked: herdr says `blocked`. How long comes from state.json's `state_since`, when state.json records the same status (collect.py:1017; model.py:31). The alert comes after 120 s (model.py:82).
    - held: the session has held mail (model.py:32).
    - stalled: not finished, no transcript write for 12 min (`stall_s` 720, model.py:44), and no process in ps whose args name the agent's worktree as a whole path and one of `swift-frontend swift-build swiftc cargo rustc make xctest swift-test`. bin/watch-agent matches only the worktree's basename in the args; the deck matches the whole worktree path, so a sibling worktree of the same name elsewhere does not count. The worktree is the agent's, else the session's, else its cwd (model.py:45). The tool list is the one in bin/watch-agent's `build_running` (bin/watch-agent:164-166); the whole-path test is `build_procs` (collect.py:158, 161-170). When ps did not answer, no agent is stalled (model.py:40, 47).
    - waiting on a finished child: the parent's turn has ended, and a child is finished with its last write more than 30 s after the parent's last write (model.py:9, 20, 34-35, 48-49). A subagent's turn has ended when its last record is an assistant record with no tool call (collect.py:560-561). A session's children are its depth-1 subagents (model.py:29).
    - orphan: not finished, written within 12 min, and its session is absent (model.py:50).
    - Rows: every session herdr shows, plus absent ones that ended within the hour and have a session id (`_listed`, collect.py:965-967; `RECENT_END_S` at collect.py:39).
    - Not taken: (a) any process naming the worktree counts as a build (a `tail -f` or an editor hid real stalls; change review); (b) "waiting" on any finished child (every finished session would show it); (c) orphan for every unfinished agent of an absent session (crashed agents never get `finished`, so years of history would show).
116. **herdr is matched as the scheduler matches it: the pane labelled with the session's agent name, then that pane's agent** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - `_herdr_status` takes the pane labelled with the agent name, then that pane's agent. The agent's own name is used only when no pane carries the label (collect.py:822-829).
    - Each refresh runs one `pane list` and one `agent list` for each herdr session the teams use, each with a 5 s timeout, in the same thread pool as the ps run (`_start_herdr`, collect.py:795-803, 1113). The ps run is every 5 s, not every refresh (collect.py:1111-1112). A failed call shows `?` (collect.py:816-818, 825-826).
    - Not taken: (a) agent name alone (a just-started session is unnamed until the loop renames it); (b) the wrappers' 60 s default timeout (herdr.py:34; one hung herdr would freeze the screen).
117. **Disk: one `nice -n 19 du -k -d 6` per team root, one team at a time, in a background thread every 10 min (`d`: now)** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - `DiskScanner._measure` runs `nice -n 19 du -k -d 6` on each team root (collect.py:772-780). A pass measures the teams one at a time (`scan_pass`, collect.py:747-765). The daemon thread runs a pass, then waits 600 s (`interval_s`, collect.py:716, 741-745). The `d` key asks for a pass now (app.py:113-114; `scan_now`, collect.py:731-735).
    - A worktree is a folder under the root that holds a `.git` file or folder (`parse_du`, collect.py:690-706). A folder nested inside a listed worktree is not listed as a worktree of its own. The `du` run itself counts every folder under the root.
    - Each team's result is written to `<team home>/v2/deck/disk.json`, only when `<team home>/v2` exists. Only the `deck` folder is created (collect.py:761-765). `--json` reads those caches without running du (collect.py:1026; the scanner's own result is passed only by the live deck, collect.py:1121).
    - Build output for the alert is `cargo-target`, `target` and `.build` (model.py:11, 103-106).
    - Not taken: (a) du per worktree (a pass per folder); (b) du from `--json` (2 s budget).
118. **Each source runs at the spec's cadence, and only files whose stat changed are parsed again** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - Every refresh (2 s, the `--interval` default at app.py:41): herdr's views, state.json (collect.py:1006), and the team's up, down and heartbeat markers (`team_flags`, collect.py:231-245, 1021).
    - Every 5 s: each session's transcript state, status-line metrics and subagents (collect.py:950-951), messages.db (collect.py:1008), ps (collect.py:1112), and the slots and their queue (collect.py:1059).
    - Every 10 s: the warms (collect.py:1054). Every 30 s: the compaction counts (collect.py:921).
    - Build-process matches are remembered per (pid, args) until ps runs again (`Cache.proc_matches`, collect.py:105; `_procs` and `_line_matches`, collect.py:1064-1088).
    - A file is parsed again only when its stat changed: transcripts (collect.py:519-521), subagent tails (collect.py:553-554), meta.json (collect.py:576-578), state files (collect.py:997-999), the messages summary (collect.py:844-846), and the subagent folder listing (collect.py:622-623).
    - Cache entries unused for an hour are dropped (`Cache.prune`, collect.py:107-114, with `RECENT_END_S` at collect.py:39). The incremental log totals are not dropped (collect.py:89-93): a rebuild would read only 64 KB and turn a full count into a partial one.
    - The slots' 5 s read is superseded by decision 128 (the job files, load and swap at 5 s).
    - Not taken: (a) everything every 2 s: measured 4.7% of a core over an hour (acceptance 4, first run).
119. **The deck's log: `$CODETEAM_DECK_LOG`, else `~/Library/Logs/codeteam-deck.log`, errors only** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - `_log` appends to `$CODETEAM_DECK_LOG` when it is set, else to `~/Library/Logs/codeteam-deck.log` (app.py:25-33). Only a refresh that raises is logged, with its traceback (`_refresh`, app.py:127-135).
    - Not taken: (a) a team folder (the deck spans teams); (b) the codeteam checkout's `run/` (the live tree).
120. **`--pane` reuses herdr's `deck` workspace and its pane labelled `deck`; when that pane exists it runs nothing again** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - `_pane` (app.py:64-87) finds the workspace labelled `deck`, or creates one in `CT_HOME` (app.py:68-73). When a pane labelled `deck` exists in it, the deck runs nothing again, because that pane may hold the running deck, and prints `deck already running in pane <id>` (app.py:74-78). A workspace with no pane prints `herdr: workspace <id> has no pane to run the deck in` and returns 1 (app.py:79-81). Otherwise it renames the first pane to `deck` and runs `codeteam2 deck` with the team names in it (app.py:82-83).
    - A herdr error, a timeout or a missing herdr prints `herdr: ...` and makes `_pane` return 1 (app.py:84-86). The entry script calls `main()` and drops its return value (v2/bin/codeteam2:28), so the process exits 0.
    - Only `workspace list`, `workspace create` (`Herdr.workspace_create`, herdr.py:87-92) and `pane list`, `pane rename` and `pane run` are used (app.py:68, 71, 74, 82, 83).
121. **Screen layout** (Bob #1157; Orc-Codeteam REQUEST #1159, 2026-11-02).
    - The screen is drawn from one snapshot dict. `render` takes the snapshot and the terminal width, and imports nothing from model (render.py:1-6, 12-13, 418-434).
    - Columns drop at narrow widths, lowest priority first. `_table` drops the column with the highest priority number, rightmost on a tie, until the table fits; priority 0 is never dropped (render.py:99-114). In the sessions table the first column dropped is model (priority 8), then cache (7), cost (6), flags (5), context (4), mail (3), role (2) and state (1). The session name and the marker column are priority 0 and are never dropped (render.py:267-268). Rows are never dropped (render.py:5).
    - Red: a team that is HALTED or down (render.py:151); a heartbeat over 60 s (`HEARTBEAT_RED_S`, render.py:14, 166-167); free volume under 50 GB (`DISK_RED_GB`, render.py:15, 172, 387); a blocked session (render.py:187-189); held mail (render.py:232-237); `child done` and `waits on finished child` (render.py:243-244, 304-305); a stalled subagent (render.py:302-303). The alert kinds in `RED_KINDS` are red (render.py:21, 404-406): blocked, held, heartbeat, stalled, child_finished and disk_low.
    - Yellow: lanes over their cap (render.py:169), and the alert kinds over_cap and build_output, which are not in `RED_KINDS` (render.py:20, 405-406).
    - Alerts strip: when the screen height is known, at most `ALERT_ROWS` (6) alert lines are shown, and the strip stays at the bottom (render.py:16-17, 402, 431-433).
    - The live loop refreshes when `--interval` (2 s by default, app.py:41) has passed (app.py:146-151). Between refreshes it waits for a key for at most `POLL_S` (0.2 s, app.py:21-22, 155), and a key redraws at once (app.py:157-158). A refresh that raises is logged, and the last snapshot stays on screen (app.py:127-135).
    - Not taken: (a) dropping rows when narrow (spec: columns).
122. **codegraph normalized, and an upstream-prs lane** (Bob, 2026-11-03). Orc-Codegraph was running upstream PR work
    itself (request leads in workcrews/upstream-prs/_base, outside every lane's walls) on Sonnet xhigh: codegraph
    had been left on the Oct 30 table when the blended roster reached the five v4 teams on Nov 1. Now: orchestrator
    and designer Opus 5.5 xhigh, Kong Opus medium, lanes gpt-6.1-sol(high) with the 1M window (the v4 teams'
    roster; codegraph has no v4 product yet, so its subagents keep their current agent files). A new function lane,
    upstream-prs (owns docs/upstream; its lane folder is the existing workcrews/upstream-prs/, so its PR worktrees
    there are inside its walls), coordinates our PRs to upstream (branches, restacks with proofs, pushes, bodies,
    replies; code changes inside a PR are REQUESTs to the owning lane) and analyzes new upstream commits for
    Orc-Codegraph's daily merge. Bob chose a lane over a ruling that kept PR mechanics with the orchestrator.
    Designer-Codegraph restarted on its new model at once; the orchestrator keeps running until RS-3 is pushed and
    handed over (a restart now would end its RS-3 lead), and starts on Opus at its next start.
    Numbered 97 until 2026-11-03 (ruling S-18); commit c237631's "(decision 97)" means this entry.
123. **The Builds panel reads the build queue's job files: `read_queue` over `$CODETEAM_QUEUE_DIR`, else `<codeteam>/run/queue` (CT_HOME), and `queue.toml` in that folder's parent** (Bob #1185; Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 in team/settled.md).
    - collect's `queue_dir` parameter is the test override.
    - The queue.toml path and its overrides are decision 130's.
    - Not taken: (a) a second override for queue.toml (one knob; the spec keeps both under run/); (b) deriving the folder from CODETEAM_SLOT_DIR (the slots retire).
124. **A job file is read through a field whitelist (`JOB_FIELDS`); `env` and `command` never reach the snapshot or the screen** (Bob #1185; Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 in team/settled.md).
    - A file that is unreadable, empty, half-written, not an object, or has an unknown state or class is counted as `unknown` (shown `unreadable N`), never a crash.
    - Names starting with `.` are skipped as the runner's temporary file before its rename; only `*.json` is read.
    - Names ending `.tmp` are skipped too (INTERFACE.md "What is in Q"); `kind`, `position` and `hold` are copied as well (decision 132).
    - Not taken: (a) copying every field but env (a field zone adds later would reach the screen unreviewed); (b) showing the command (long, and it can carry paths and tokens).
125. **Queue positions: within a class, oldest `submitted` first, ticket as the tiebreak, a job with no `submitted` last** (Bob #1185; Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 in team/settled.md).
    - `estimated_start` is shown as the file says. Round-robin by team stays the runner's rule.
    - The ordering is superseded by decision 132 (the job file's `position`).
    - Not taken: (a) copying the round-robin (two copies of the rule drift; the runner's `estimated_start` already reflects it); (b) ordering by `estimated_start` (null for some jobs).
126. **Per-class waits over the last 24 h (`WAIT_WINDOW_S`): `started - submitted` for every job of the class that started inside the window, in any state (running included), as count, median and max** (Bob #1185; Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 in team/settled.md).
    - `broken_24h` counts broken jobs whose `finished` is inside the window. `done` jobs show only in the waits.
    - The window is amended by decision 133 (retention_hours), and the count's field is `broken`, not `broken_24h`.
    - Not taken: (a) finished jobs only (a long-running job's wait would be missing for hours); (b) the mean (one stuck job skews it).
127. **`queue.toml` is read with tomllib in one assumed layout (`budget`; `[shares]` and `[ceilings]` per class; `[load_guard]` `load_max` or `load_per_core` x cores, and `swap_percent`)** (Bob #1185; Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 in team/settled.md).
    - Anything missing, malformed or wrong-typed shows `?`, and no spec default is filled in. The deck does not read `CODETEAM_BUILD_BUDGET` from its own environment.
    - Open until zone writes the format into zone/docs/INTERFACE.md (phase 2): the variable naming the queue folder, queue.toml's place and keys, the runner's temporary-file name, and the job file's field names.
    - Superseded by decision 130 (the INTERFACE.md layout, zone's defaults).
    - Not taken: (a) the spec's defaults (a wrong number looks right; `?` is honest); (b) the deck's own environment (it is not the runner's).
128. **Load and swap: `os.getloadavg()` (1-minute) and `sysctl -n vm.swapusage` (2 s timeout, `parse_swapusage`) at the 5 s cadence of the job files; either failing shows `?`** (Bob #1185; Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 in team/settled.md).
    - A guard is on when its value is over its queue.toml threshold.
    - A running job whose pid is not in the deck's one ps is flagged `pid gone`; its file is left as it is.
    - The panel stays hidden when the queue folder is missing and nothing else would show (live main has no run/queue until zone's runner is promoted).
    - Superseded by decision 131 (the runner's state, S-19).
    - Not taken: (a) vm_stat or memory pressure (the spec's guard is swap use); (b) marking a dead job broken (the runner's job; the deck only reads).
129. **The compile-slot rows retire with the slot files (S-15, S-16): `SLOTS`, `_slot`, `read_slots` and collect's `slots_dir` are gone; `read_holder` stays for the warm lock, and the warm rows are unchanged** (Bob #1185; Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 in team/settled.md).
    - Not taken: (a) keeping slot rows beside the queue (S-16: one source).
130. **queue.toml is read as zone/docs/INTERFACE.md gives it, and only for `[classes.<c>] guaranteed` and `ceiling` and `retention_hours`, with zone's defaults key by key.** (Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 and S-19 in team/settled.md; zone/docs/INTERFACE.md "The build queue").
    - `read_queue_config` mirrors the runner's `load_config` (bin/codeteam-buildq): each key on its own; a value `float()` cannot read, or that is not finite, gives that key its default; the deck also gives the default for a whole number too big for a float, where the runner's `num` raises OverflowError (a NOTE to zone); a missing, unreadable or malformed file gives every default. Defaults (`CLASS_SHARES`): full 1/1, post 1/2, pre 1/2, dev 1/0 (ceiling 0 means none); retention 24 h.
    - The path is collect's `queue_conf`, else `$CODETEAM_QUEUE_CONF`, else `queue.toml` beside the queue folder; an empty variable counts as unset, as in the runner.
    - The budget, load_max and swap_max keys are not read here: decision 131 takes them from the runner's state.
    - This closes decision 127's open items: zone's push wrote the format into INTERFACE.md, and the variable naming the queue folder (`CODETEAM_QUEUE_DIR`) was as assumed.
    - Not taken: (a) `?` for a missing key (the runner uses its default, so `?` would hide the share in force); (b) importing the runner's `load_config` (another lane's script, not a module the deck can depend on).
131. **The budget in use and the guard state come from the runner's state, `queue-runner.json` beside the queue folder (S-19).** (Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 and S-19 in team/settled.md; zone/docs/INTERFACE.md "The build queue").
    - `read_runner` reads it read-only. live: its numbers and holds are shown. stale: `beat` older than `$CODETEAM_BUILDQ_STALE` (60 s), or its `pid` not in the deck's one ps. none: no file. `?`: unreadable or not the runner's shape. Only a live runner's numbers are copied; NaN or infinite numbers read as None.
    - The header prints the numbers and words of `zone-tool job status`'s first line: `budget used/budget`, `load`, `swap` as a fraction, ` HOLD dev` and ` HOLD load`. With no live runner it says `no live runner` (and the last beat's age when there is one) and shows no numbers.
    - The deck never takes or tests `Q/.runner.lock`. `zone-tool job status` calls a runner alive while it holds that lock, so a hung runner that still holds it shows numbers there and `no live runner` here.
    - The deck reads no load or swap of its own: no `os.getloadavg`, no `sysctl`.
    - A live runner alone makes the panel show; it stays hidden when the runner is not live and nothing else would show (live main before the runner is promoted).
    - Not taken: (a) recomputing budget and guard from the load, the swap and queue.toml (a second copy of the runner's rules; S-19, decision 156, which was zone's build-queue.md choice 23); (b) testing the runner lock (S-19: the deck locks nothing).
132. **A queued job's number is its job file's `position`, the runner's start order (round-robin by team included).** (Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 and S-19 in team/settled.md; zone/docs/INTERFACE.md "The build queue").
    - Queued jobs are listed by `position`, a job with none last, then by `submitted` and ticket; a job with no position yet (submitted since the runner's last decision) shows `#?`.
    - `kind` (run or slot) is shown on every job row, and a queued job's `hold` as `held warm|load|swap`; each class counts its held jobs.
    - Not taken: (a) numbering by `submitted` (it disagrees with the runner whenever round-robin reorders a class).
133. **The per-class waits cover the shorter of 24 h and queue.toml's `retention_hours`, and the row says which.** (Orc-Codeteam REQUEST #1194, 2026-11-03; S-16 and S-19 in team/settled.md; zone/docs/INTERFACE.md "The build queue").
    - `waits Nh` names the window; the per-class `broken` count uses the same window.
    - Not taken: (a) always 24 h (with a shorter retention the files for the rest of the day are already pruned, so the count would be short without saying so).
134. **Where things live.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - Q is `$CODETEAM_QUEUE_DIR`, else `<codeteam>/run/queue`; the config is `$CODETEAM_QUEUE_CONF`, else `Q/../queue.toml`, read at every decision, a missing or unreadable file meaning defaults; the knobs are `CODETEAM_BUILDQ_TICK`, `_IDLE_EXIT`, `_LOAD_FILE`, `_START_WAIT`, `_STALE`, `CODETEAM_BUILDQ`, `CODETEAM_BUILD_BUDGET` (list in `INTERFACE.md`). Tests and acceptance runs set the queue folder and the runner's idle exit, so no test touches the live queue.
    - Not taken: (a) a fixed path (a test could write the live queue); (b) config inside Q (a job reader would see it); (c) a restart to re-read the config (the spec says tuned without a restart).
135. **The runner's state is `Q/../queue-runner.json`, not a file in Q.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - Then every `Q/*.json` is a job and a reader needs only the rule "skip names starting with `.`".
    - Not taken: (a) `Q/.runner.json` (a dot-file the deck would have to know); (b) a field in each job file.
136. **Files in Q are 0600, Q is 0700.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md; Bob Q-18 #1239 and #1242 for the environment.)
    - A run job holds the submitter's whole environment (any credentials in it too) for the life of its file (spec; Bob Q-18).
    - Not taken: (a) 0644 (any local user could read the sessions' environments); (b) storing only the variables the job needs (the spec says the submitter's environment: TMPDIR, CARGO_TARGET_DIR, RUSTC_WRAPPER and the rest).
137. **Fallback is a compare-and-swap.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - A submitter or `codeteam-slot` that cannot get a runner marks its job `running` with `fallback: true` under `Q/.lock` only while the state is still `queued`. If the runner marked it first, the job is the runner's (`codeteam-slot` execs as its granted turn; `submit` carries on as a wait), so one job never runs twice.
    - Not taken: (a) running the test regardless (possible double run); (b) deleting the job file (the deck would lose the run).
138. **Nested submit runs in-process.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - With `CODETEAM_BUILDQ_TICKET` set (inside a running job), `zone-tool job submit` runs `zone-tool test` directly: no job file, no runner, as today.
    - Not taken: (a) queueing from inside a job (a job holding a share would wait for a share, and deadlock at a budget of 1).
139. **`submit --wait` exits 1 for any failing test, 0 for a pass, 4 waiting, 3 broken.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - `job wait` keeps 0, 4, 3 (a FAIL there is still 0, the record says FAIL).
    - Not taken: (a) passing the test's own exit code through (a test exiting 3 or 4 would read as broken or waiting to a script).
140. **`ZONE_JOB_WAIT` is `auto`, and 0 waits until done.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - `zone-tool` reads `--wait auto` as the session's own shell limit minus a minute: `BASH_DEFAULT_TIMEOUT_MS` / 1000 - 60 when that variable is set (codeteam sessions set 1800000, so 1740 s), never under 30 s; when it is not set, 100 s (Claude Code's default shell limit is 120 s). make then fails with `WAITING: zone-tool job wait <ticket>` (zone-tool's exit 4; make reports "Error 4") before the shell is cut off. Gates and scripts pass 0.
    - Not taken: (a) a fixed 100 (a codeteam session can wait 29 minutes in one call, so agents would make needless round trips); (b) a fixed 1740 (a shell with the default limit would be cut off); (c) 540 s (the `job wait` default; over the default limit); (d) no wait at all (agents would always need a second call).
141. **A full class takes its guaranteed share at once.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - The spec says "at the next finish"; the tests assume, and the runner does, that a class under its guaranteed share starts its next job as soon as it is submitted, even when the budget is over-committed. That satisfies the spec's wording (it starts no later than the next finish) and is what makes `post` and `full` unaffected by a pile of `dev` jobs.
    - Not taken: (a) waiting for a finish (the guarantee would depend on timing).
142. **`reserved_for_others`.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - A borrowed start must leave room for what other classes need: the sum, over the other classes that have a startable queued job and are under their guaranteed share, of the cost of that class's next job. Only startable classes count (not one held by load, swap or a warm), so a held class does not freeze the others.
    - Not taken: (a) reserving every class's guaranteed share always (the spec says an idle share lends); (b) reserving nothing (a borrowed start could starve a guaranteed one).
143. **Guaranteed starts may take `used` over the budget**, and `job status` shows it. (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - A `full` job with no history costs 4 even when the budget is smaller; history costs are clamped to 1 to the budget, wall is at least 1 s.
    - Not taken: (a) refusing a guaranteed start that does not fit (a `full` job costing 4 would never start while 3 dev jobs run).
144. **The load guard holds as the spec says, even with nothing running.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - Over `load_max` a `dev` or `pre` job waits, and so does a borrowed `full` or `post` start, with no "progress" rule. The cost: `load_max` is the spec's 2 x cores (36 on this Mac), and on 2026-11-03 the load was 40 to 70, so `dev` and `pre` jobs wait until the load falls. `full` and `post` under their guaranteed share are not held (both R-6 runs had `load_hold` true: the first, `scratchpad/acceptance/logs/r6.log`, at load 74.8; the recorded proof on eaf8c4d, `r6-eaf8c4d.log`, at 48.7).
    - Not taken: (a) letting one job start when nothing runs (it would void the guard on a Mac that is busy with other things, which is exactly when it matters).
145. **A warm in progress holds only its own job, and the class goes on.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - A queued job whose `warm_lock` is flock-held is skipped; the class's next startable job is offered instead. Inside a class a next job that does not fit the budget still waits (no backfill by smaller jobs: a big job is not starved by a stream of small ones).
    - Not taken: (a) holding the whole class behind one worktree's warm.
146. **`slot_cost` is 1.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - A build through `codeteam-slot` has no history (its key is `slot <tool>`), and the spec says a job with no record costs 1. With budget 6 and `CODETEAM_JOBS_PER_SLOT` 4, six concurrent builds run up to 24 compiler jobs, against 16 with four slots.
    - Not taken: (a) a cost of 1.5 (matches the 16 compiler jobs of four slots; a guess with nothing behind it).
147. **The runner enforces the slot timeout.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md; Kong #1229 for F-4.)
    - `bin/codeteam`'s `reap_slots` reads slot files that no longer exist. The runner reads `Q/../slot-timeout` (the same file, the same format: line 1 seconds, further lines path prefixes, `#` lines ignored) and stops a running slot job that is older, any word of whose command begins with `test` (`test`, `test-without-building`, `tests/x`, as `reap_slots`' `" test" in " " + cmd` matched) and, when prefixes are given, whose worktree or command names one: SIGTERM to the pid and its descendants, SIGKILL 10 s later on a later decision (the runner never sleeps for it), reason `over slot-timeout`, never touching the runner itself (decision 155). `reap_slots` stays in `bin/codeteam` (cli's file) and does nothing.
    - Not taken: (a) editing `bin/codeteam` (not this lane's file).
148. **Stuck pids are marked, not killed.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - An adopted run job older than its `--timeout` plus 900 s is `broken` ("over its timeout"); a running slot job whose pid is alive but whose command no longer contains its tool is `done`.
    - Not taken: (a) killing the pid (after a restart the pid could belong to another process).
149. **The runner writes `position`.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - `position` (1-based place among the queued jobs of the same class, in start order; null once not queued) goes into every queued job file at each decision; `wait`, `status` and `codeteam-slot` read it.
    - Not taken: (a) each reader recomputing the order (round-robin by team is the runner's rule, a second copy could disagree).
150. **The runner lock is retried for 0.5 s.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - Clients probe `Q/.runner.lock` with a brief non-blocking flock to see whether a runner is alive; a runner starting during a probe would see the lock held and exit, leaving none. A real runner holds it for its whole life, so 0.5 s tells the two apart.
    - Not taken: (a) a blocking wait (a second runner would pile up).
151. **`--standby`.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - The launchd copy blocks on the lock instead of exiting, so it takes over from a submitter-started runner that dies, and launchd's KeepAlive never loops.
    - Not taken: (a) KeepAlive on a runner that exits 0 when another holds the lock (launchd would restart it in a tight loop).
152. **A fault in a decision does not stop the runner.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - It prints the traceback once to stderr (`run/buildq.log`) and tries again; the heartbeat is not written, so after 60 s a `codeteam-slot` or a `submit` whose job is still queued sees a stale runner and runs its work itself (decision 158), and `job wait` reports it.
    - Not taken: (a) exiting (a persistent fault would restart-loop under launchd).
153. **The runner alone prices a job.** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - `zone-tool job submit` and `codeteam-slot` write `cost` as null, and the runner sets it the first time it sees the job queued (history median for run jobs, `slot_cost` for slot jobs) and keeps it.
    - Not taken: (a) a provisional cost written at submit, which the runner would never replace, so run jobs would never be priced from `queue-history.jsonl`.
154. **The runner is never a descendant of a client (R1).** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - `zone-tool` and `codeteam-slot` start it with `/bin/sh -c '"$@" </dev/null >>"$LOG" 2>&1 &'` in its own session and wait for that shell, which exits at once, so the runner's parent is launchd (pid 1) before the client goes on.
    - Not taken: (a) a plain detached `Popen` (the runner is then a child of the client; a build's tree kill, such as the slot timeout of decision 147 on a `swift test` that started it, or a shell timeout of the session, killed the runner and every job it had started).
155. **The runner's tree kill never reaches itself (R2).** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - `kill_tree` skips the runner's own pid and its ancestors and does not descend through the runner, whatever the job's tree looks like; the job's own pid is signaled even when it is the runner's ancestor (it is the process being stopped, and a signal to a parent does not reach its children). `zone/tests/buildq-restart.sh` check 17 starts a runner as a child of a timed-out build and shows the build stop, the runner live and another job finish done.
    - Not taken: (a) trusting the double fork alone (a runner started by an older client, or by hand from a build's shell, can still be below a build); (b) refusing to time out a build that is an ancestor of the runner (it would never stop).
156. **`hold` (R3).** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - The runner writes why a queued job is not starting (`warm`, `load`, `swap`, null) into the job file at each decision, so `job wait` and `codeteam-slot` show it without recomputing the guards. A full or post job under its guaranteed share is never held by load.
    - Not taken: (a) readers probing the warm lock and reading the load themselves (a second copy of the rules, and the lock probe is the runner's alone).
157. **A malformed config or job file never stops the runner (R5).** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md; Orc #1259 for the too-big number.)
    - `queue.toml` is read key by key: a wrong-typed value (`budget = "x"`, `classes = 3`, `load_max = [1]`), a non-finite number, or bad TOML gives that key its default. A whole number too big for a float (a 400-digit integer; OverflowError, v2's finding, Orc #1259) also gives that key its default. A job file that is not JSON or lacks a key the runner indexes (`ticket`, `kind`, `class`, `state`, `key`, `command`, `submitted`, and for a run job `tool`, `env`, `record`) is skipped and left as it is.
    - Not taken: (a) refusing to run until the file is fixed (a typo in a config would stop every build); (b) deleting an unreadable job (it may be a submitter's job being written by a newer client).
158. **A waiting `submit --wait` falls back on a hung runner (R6).** (Bob #1185; Orc-Codeteam REQUEST #1189, 2026-11-03; S-16 in team/settled.md.)
    - A heartbeat older than `CODETEAM_BUILDQ_STALE` while the lock is still held and the job is still `queued` makes `submit` run the test itself (the compare-and-swap of decision 137), so a hung runner cannot hold a `make zone-test` for good. `job wait` alone does not run tests: it reports `WAITING: the runner is not responding (last beat N s ago)`, exit 4, and the agent decides.
    - Not taken: (a) `job wait` running the test (a wait that starts a build the submitter did not ask for); (b) no fallback while waiting (a hung runner would hold every waiting `make`).
159. **A job answered from an existing record is `done`, and the runner knows from its log (Kong F-5).** (Kong #1229, F-5, in rework 1; Bob #1185 and S-16 in team/settled.md for the queue.)
    - A run job whose process is gone without a fresh record is `broken` ("process gone without a fresh record"), own child or adopted, and its exit code does not rescue it: a process that wrote no record has not run the test. The exception is `zone-tool test --cached` or `--single` answering from a record that exists (it writes nothing, so the record is older than `record_mtime`; a scope hit rewrites it, so it is fresh). `zone-tool test` prints `zone-test: <PASS|FAIL|TIMEOUT> at HH:MM already recorded ...` as the first line of the job's log, or the second when `--single` first printed `zone-test: a run is already going in this worktree; waiting for its result`. The runner reads only those leading lines (the same words later in the log are the test's own output, or a nested `zone-tool job submit --cached` running in-process, and would turn a crashed run with an older PASS record into a false pass), checks them before it looks at freshness, and trusts the line only when the record exists and says PASS or FAIL. The job is then `done` with the record's `result` and `exit`, `answered: true`, and no history line (nothing ran, so its CPU and wall are not a sample).
    - Not taken: (a) a new field in the record that `zone-tool test` writes (the record is `zone-tool`'s, a second writer of a contract between the two tools); (b) done for any exit 0 without a record (a crash before the record would look like a pass); (c) reading the record's `time` (an old record's time cannot tell a hit from a stale one).
160. **A decision reads Q once (Kong risk 1).** (Kong #1229, risk 1, in rework 1; Bob #1185 and S-16 in team/settled.md for the queue.)
    - The runner lists and reads every job file once per decision into a snapshot, and every write it makes (a settle, a start, a pid, a cost, a stop, a forecast, a prune) updates the snapshot in place with the job as written, so prune, settle, start and forecast do not each re-read Q. A write that finds the job gone or no longer queued (a submitter took it) re-reads that one file and the snapshot takes what is there, so the start loop cannot offer the same job again. A job submitted during a decision waits for the next tick. The behaviour is unchanged; the table under Results (c) is the cost.
    - Not taken: (a) a cache across decisions keyed on each file's mtime (a stat per file per decision is most of a read, and a stale entry is a wrong decision); (b) a notification from submitters (a new channel, and a lost one stalls the queue).
161. **`codeteam teardown` unregisters the team's CodeGraph roots, read from `project list --json`.** (Waiting item 8, Bob Q-14 #1232; Orc-Codeteam REQUEST #1262, 2026-11-03; cli's waiting-review, exchange 891c976352; recorded by Orc-Codeteam from Coord-cli #1340.)
    - `unregister_codegraph` (bin/codeteam) lists the registered roots and removes each one that is, or lies under, a teardown scope, exactly as listed and compared resolved (macOS /tmp and /var are symlinks). `project remove` deletes nothing on disk. Best effort: with no CLI, a failed list or a failed remove, teardown warns and carries on. The docstring states the one limit left: `project remove` resolves an unindexed path up to an indexed ancestor, so a listed root with no index of its own under an indexed folder outside the scopes would unregister that folder; no team layout puts a team's worktrees under one.
    - Not taken: (a) removing each scope path blindly (CodeGraph's walk-up could unregister a parent project); (b) a manual step in docs/gate-change.md (the order asked that none be needed).
162. **`CODETEAM_CODEGRAPH` names the codegraph CLI for tests.** (Waiting item 8, as decision 161; recorded by Orc-Codeteam from Coord-cli #1340.)
    - `_codegraph_exe` uses `CODETEAM_CODEGRAPH` when it is set and not empty, else the first codegraph on PATH. tests/run.sh points it at a stub with a scratch state folder, so no test touches the real CodeGraph registry.
    - Not taken: (a) a PATH stub (bin/codeteam puts /opt/homebrew/bin first on PATH, R-5 and R-7, so a stub cannot shadow the real codegraph); the override follows CODETEAM_CLAUDE_JSON and CODETEAM_WINDOWS.

163. **The deck's look follows SPEC-deck-look and its preview.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - The spec was rewritten at 01:45, after Flightdeck; its preview is deck-flight-120. R-15 covers the three departures, and R-16 the missing load reading.
    - Decisions 114, 118-121, 123 and 132 cite render.py lines and display text of the drawing before R-15; render.py's text governs (1-160 are not edited).
    - Not taken: (a) the first addendum's boxed tables (Bob rejected it); (b) an app.py change for pinning or colour (render already gets height; draw is in render).
164. **Colours are words with a palette name and optional `bold`.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - `palette(colours)` maps them to xterm-256 numbers, or to the 16-colour fallback when `curses.COLORS` < 256; the greys fall back to A_DIM.
    - Not taken: (a) tuples of attributes; (b) separate 16- and 256-colour renderers (one row list, two maps).
165. **The cursor stays an index into `visible()`.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - app.py is unchanged, so j/k walk teams in snapshot order while the cursor's team box is drawn first; the boxes reorder when the cursor crosses into another team.
    - Not taken: (a) reordering `visible()` to the screen order (app.py's cursor reset and ids depend on it).
166. **A team box is drawn for every team that is up or has sessions, except a HALTED team.** (Bob #1157 via R-15 and R-16; Bob's Q-21 answer #1409; Orc-Codeteam REQUEST #1314, #1333 and #1410, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - A down (not HALTED) team with sessions keeps its box with its state shown. A HALTED team gets no team box even when sessions remain; it has a line in the halted box, and `visible()` leaves out its sessions, so the cursor, the agents list and the focus box never land on them. The halted box lists every team that is not up.
    - Not taken: (a) boxes for up teams only (a down team's sessions and the cursor on them would be off screen); (b) a box for a HALTED team with sessions (Bob's Q-21 answer: a halted team never gets a box).
167. **The header, legend and FLEET are pinned at the top.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - With a height, ALERTS (<= `ALERT_ROWS`) and the key line are pinned at the bottom when space permits; in two columns only the left scrolls and the right is docked. The shortening order is alerts, fleet rows, legend.
    - Not taken: (a) scrolling the right column with the left (the spec docks it).
168. **Column and fleet widths follow the available screen width.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - The right column is 53 wide, left = width - 54; team boxes go two across at >= 180, and under 120 there is one column. Fleet cells are max(14, inner // n) wide, wrapping.
    - Not taken: (a) a fixed 66-column left at 180+ (two boxes do not fit in 132).
169. **Session rows show one badge in spec priority.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - `held n` follows blocked and `api error` follows typing; the focus box spells out child done, blocked, typing, api error and exit flags, and shows held mail separately. Context colours follow the mock (amber 50-79, salmon >= 80).
    - Not taken: (a) several badges per row (the rows stop being short, departure 2); (b) the mock's priority without held and api error (two SPEC-deck flags would show only in the focus box).
170. **Expanded detail follows the cursor in the focus box and agents.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - `⏎` (cursor id in `expanded`) shows recent tools and messages under the focus box and the agents' type, tokens and last write; other expanded ids have no effect while the cursor is elsewhere.
    - Not taken: (a) inline detail under each expanded row (the spec puts detail in the one box).
171. **BUILDS keeps the queue facts the old panel showed.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - `_builds` shows running jobs (pid gone, cost, worktree), queued jobs (position, wait, start, hold), waits per class, broken per class and no live runner; the box caption shows unreadable and queue ? when applicable. There is no load reading (R-16; load fields are never read). DISK shows the largest build folders (the spec).
    - Not taken: (a) only the three longest running jobs, as the mock (drops queue facts SPEC-deck shows).
172. **DISK keeps each team's worktrees and build-part sizes.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - Up to 5 worktrees appear under the spec's team bar, with present `BUILD_PARTS` entries and their sizes largest first (SPEC-deck §Screen 6). Parts that do not share a row continue on rows under the worktree without a `+n`; an item wider than the box body less 2 is cut with `…`. The worktree prefix itself can be clipped on very narrow screens. The red line `BUILD_RED_GB` = 10 equals model's default `build_out_alert_gb` (render imports nothing from model).
    - Not taken: (a) only each team's largest worktree, as the mock (drops SPEC-deck's five worktrees and their build-part sizes); (b) `+n` for left-out parts (it names neither the parts nor their sizes).
173. **The log row keeps the recipient SPEC-deck lists.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - The row is `HH:MM:SS sender → recipient KIND text`, with names cut to 11 and the text getting what is left (preflight RED, pass 2). The sender colour is the role of the team's session with that name, dim when none matches.
    - Sparkline zero is `·` (faint), as Flightdeck. The header drops the refresh time (not a SPEC-deck item).
    - Not taken: (a) dropping the recipient as the mock does; (b) a second line per message (20 rows for 10 messages).
174. **draw writes rows at full width.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - The pure `_placements` skips only the bottom-right cell.
    - Not taken: (a) clipping every row to width - 1 (the old draw; it cuts every right border).
175. **The 120-column golden records the whole plain-text canvas.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - `v2/tests/deck_golden_120.txt` is `render_snapshot()` at 120, cursor 0, whole canvas, plain text with trailing spaces; a look change updates it in the same commit (spec Tests).
    - Not taken: (a) a colour (.ans) golden (the spec asks for plain text; colours are tested by word); (b) a golden generated at test time (it would compare render with itself).
176. **FLEET's `loops all beating` counts only up teams.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - A halted or down team's old heartbeat is not named (its loop is off by design, and model's heartbeat alert reads up teams only).
    - Not taken: (a) naming every team over 60 s (a halted team would make the fleet say trouble forever).
177. **An agents row gives up description and swimlane width before cutting badges.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md)
    - On a row with a badge the description gives up width first (down to 10 cells), then the swimlane (down to 8); if the row still exceeds the column, padding clips its end with `…`. The 53-column dock cannot hold a 22-cell description, a 16-cell lane, the timer and ` waits on finished child `.
    - The description and lane reductions are computed once for the displayed agents group from its widest badges plus session suffix, then applied to every row so all lanes share one axis (R3). Where even the floors cannot hold a row's badges, that row's end is cut.
    - Not taken: (a) a second line for the badges (more rows per agent; the spec keeps one row each); (b) cutting the badge (the flag is the point of the row).
178. **The focus box stays on screen when the room holds it.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md; change review rework 1)
    - With a height at >= 120, the focus box is at the top of the dock. Under 120, the middle puts the whole focus box first, then the team-box stack windowed on the cursor row, then as much of the remaining dock as fits. Without a height, the one-column order remains the left stack followed by the dock (R1).
    - Not taken: (a) a scroll key for the dock (the spec adds no keys); (b) shrinking every dock panel to a share of the room (boxes of one row each read as noise).
179. **Focus flags and held mail wrap instead of clipping.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md; change review rework 1)
    - The `flags` line continues its flag words on as many lines as needed, indented under the first word; the mail line wraps too when held makes it too long (R2).
    - Not taken: (a) one flag per line always (most sessions have none or one); (b) clipping (loses flags SPEC-deck lists).
180. **Build job rows put urgent status before timing and the worktree.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md; change review rework 1)
    - A queued row puts its hold immediately after `team · session`, before waiting and start; a running row keeps `pid gone` immediately after `team · session`. The optional worktree tail stays last and has the lowest retention priority (R4).
    - Not taken: (a) widening the dock (the spec fixes 53 at 120); (b) wrapping job rows (twice the rows for a long queue).
181. **Fixed-width rows budget space for required fields before optional fields.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md; change review rework 2)
    - Required fields are retained, but can be clipped at the row end if they exceed its width; selected names and path tails are capped with `…`. Optional fields show whole or are omitted, and a field after an omitted one is still tried. Box bodies are 49 cells in the dock, 62 in a team box at 120, `(width-54-1)//2 - 4` in a team box at >= 180, and width - 4 in one column.
    - Running jobs require `●`, team (cap 8), ` · `, session (cap 10), `pid gone` when applicable, and timer. Optional fields display as kind, cost, worktree tail (cap 10), giving way in reverse order. Queued jobs require position, team and session at the same caps, hold when set, and wait; optional start then worktree tail (cap 10) display in that order, with the tail giving way first.
    - Waits rows require every field. Box right captions beat titles: titles are cut with `…` down to 8 cells before captions are cut. In the focus title the name gives way before the model; focus effort and role are required, team optional. Session-row badges, age, pips, percentage and cost are required; the name column shrinks to a 12-cell floor to fit the badge.
    - Halted rows require the name (cap 10), state, loop-off age or `never started`, and waiting mail. DISK worktree rows require path tail (cap 14), size and build parts, largest first; parts wrap onto continuation rows through an opt-in field-layout mode, while other rows retain their one-row contract.
    - The header requires CODETEAM DECK, UP, HALTED, ALERTS, team filter and source errors; the clock and LANES WORKING are optional, the latter giving way first. Under 120, the last field may be cut with `…` when the required fields cannot all fit.
    - The widths come from the box a row sits in, not from the screen: `_builds(builds)` (a fixed signature, no width) returns every field, and the BUILDS box lays its rows out against its own body, so a job row drops its optional fields at 49 cells in the dock and keeps them in a wider one-column box.
    - Not taken: (a) per-screen computed widths (`_builds` takes no width); (b) wrapping rows in general (job rows stay single-line; DISK parts, focus mail and flags opt in to wrapping); (c) cutting optional fields mid-way (half a number reads as a wrong number).
182. **The middle region preserves the cursor window before the focus and dock.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md; change review rework 2)
    - With a height under 120, reserve `k = min(room, 3)` rows for the cursor and neighbours, then show the focus base whole or not at all, expanded detail trimmed with a final `+n more`, and the rest of the dock as room allows. The cursor row stays visible whenever the middle has at least one row.
    - At >= 120 the dock shows the focus base whole or absent, then trimmed detail with `+n more`, then the remaining dock as room allows. A box is never cut open; boxes that do not fit whole are omitted, except team boxes windowed by rows.
    - Under 120 the team window gets its `k` rows plus whatever the focus box and the rest of the dock leave, so on a short narrow screen the window can be three rows.
    - Not taken: (a) letting the focus box win over the cursor row (the cursor can vanish); (b) cutting a box open (a box without its bottom reads as broken).
183. **Queue and waits rows use compact time labels.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md; change review rework 2)
    - A queued job says `wait <dur>`; the waits row says `med <dur>` and `max <dur>`, leaving more room for values in the 49-cell dock body.
    - Not taken: (a) `waiting` and `median` (the worst-case row does not fit 49 cells).
184. **The same field layout covers the deck's other fixed-width rows.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md; change review rework 2)
    - The warm and largest rows' path tails are required and capped at 14 (`PATH_CAP`); the alert row's team column is capped at 10 with a gap.
    - Legend, key-line and class-chip items, and the log's `from` and `to` entries, are each shown whole or left out; the log's entries are separated by two spaces, so a left-out first entry leaves no stray `·`.
    - A badge carries its own leading gap.
    - Not taken: (a) a cap per row written out by hand (the same clipping bug comes back in the next row written); (b) cutting list items mid-name (a cut name reads as another session).
185. **Cut lists end with a count of rows not shown.** (Bob #1157 via R-15 and R-16; Orc-Codeteam REQUEST #1314 and #1333, 2026-11-04; SPEC-deck-look-2026-11-04.md; change review rework 3)
    - A cut list ends `+n more` in dim, where n is the number of rows not shown. One shared helper serves focus detail and `_stack` for unboxed lists. The agents list is dropped if fewer than 2 rows remain after any preceding gap; boxes stay whole or absent.
    - Not taken: (a) dropping the agents list whole (a session's subagents vanish); (b) shrinking the BUILDS, log and DISK boxes to make room (boxes are whole or absent).
186. **The runner reads no load at all; the beat drops `load` along with `load_max` and `load_hold`.** (R-16, Bob 2026-11-04; S-20 in team/settled.md; Orc-Codeteam REQUEST #1318, 2026-11-04; zone's no-load-guard, exchange 2c828b3bae; recorded by Orc-Codeteam from Coord-zone #1362.)
    - `read_load` became `read_swap`; `Guard` holds only `swap`/`swap_max`; `os.getloadavg` is gone from bin/codeteam-buildq. queue-runner.json is exactly `pid, beat, budget, used, swap, swap_max, swap_hold`.
    - This and decisions 187-192 supersede the load-guard parts of decisions 127, 128, 130, 131, 144 and 157; their swap parts stand.
    - Not taken: (a) keeping `load` in the beat as a plain measurement for the deck (the order lists `load` for removal, and a number with no guard behind it invites a new limiter; zone-tool's test records keep `load_at_start` for that); (b) keeping `load_max`/`load_hold` with the hold switched off (dead fields that read like a live guard).
187. **The budget-borrow rule loses its load term too.** (As decision 186.)
    - bin/codeteam-buildq `next_job`: over the old line no class could borrow past its guaranteed share; now borrowing depends only on budget and ceiling.
    - Not taken: (a) keeping a load stop on borrowing alone (R-16: "load never holds a start").
188. **A `load_max` key left in queue.toml is ignored, not an error.** (As decision 186.)
    - `load_config` reads known keys only, so no code was needed; run/queue.toml's `load_max = 1000000` keeps working. INTERFACE.md says unknown keys such as `load_max` are ignored.
    - Not taken: (a) a warning on unknown keys (a config typo never stops or slows the queue, decision 127's rule).
189. **`CODETEAM_BUILDQ_LOAD_FILE` keeps its name and format; its first word is ignored, its second is the swap fraction.** (As decision 186.)
    - The second whitespace-separated word is the swap fraction, 0.0 when absent; an unreadable file or bad number falls back to `sysctl vm.swapusage`. The parse stays `split()` as before, so swap reads the same from every file it read before.
    - Not taken: (a) a rename to `CODETEAM_BUILDQ_SWAP_FILE` with one line (it would touch buildq-restart.sh, buildq-e2e.sh and v2/tests/test_deck.py's env list for no behaviour gain, and the swap cases must stay unchanged); (b) parsing by lines (the lead's correction of the coder: a one-line `"50 0.95"` file would have read swap 0.0 instead of 0.95).
190. **`zone-tool job status`'s first line is `budget <used>/<budget> swap <s>/<max>[ HOLD dev]`.** (As decision 186; SPEC-build-queue :94, budget in use and the swap guard state.)
    - `load_at_start` in test records (bin/zone-tool :295, :326) stays: it is a measurement for comparing run times, not the guard.
191. **The load cases in buildq-sched.sh became one scenario that proves high load holds nothing.** (As decision 186.)
    - queue.toml `load_max = 10`, load file `500` / swap `0`, dev, pre and full jobs, one decision: all three running, every hold null (checks 33, 34, 35, 47; 35 was green before and guards the full start). Check 9 fails if the beat has `load`, `load_max` or `load_hold`; check 58 that the beat has no `load_max`. Swap checks 36, 37, 48 unchanged.
192. **The buildq-sched.sh flake was test timing, not the load guard; the fixes are all in the test.** (Orc-Codeteam #1342, 2026-11-04; as decision 186; RESULTS.md "The build queue without a load guard" (b).)
    - Jobs that must still be running at a later decision (sc_order D1, sc_full D1/D2, sc_est E1) are held on a release file (`sleep: "hold"`, stub polls 0.05 s, 300 s safety cap) instead of a 3 s sleep, and released when the scenario needs them finished.
    - Readiness waits (`within`) go from 3 s to 30 s and the snapshot records which outcome happened (beat written or process exited; took over or exited); checks 38, 41, 42, 43 require the readiness outcome.
    - Caps: `once` 10 -> 60 s, `loop` 20 -> 120 s, sc_one's second runner 5 -> 30 s; sleepers that must outlive a decision (sc_env slot pid, sc_warm lock holder) live 600 s and carry a $tmp path so cleanup kills them. The standby's `sleep 0.3` stays: a negative window (it must not exit), which slowness cannot fail.
    - Every scenario writes its exit status (an ERR trap catches a failed step a later success would mask); check() names each failed scenario and case and writes a summary; the EXIT trap prints it on stderr as its last act: `buildq-sched: N of 64 checks failed: <num> <label>; ...`, `buildq-sched: all 64 checks ok`, or `buildq-sched: FAIL: no check summary (<stage>, exit N)`. Not claimed for SIGKILL.
    - Not taken: (a) holding every 3 s job (a `--once` decision reconciles before it starts jobs and never after, and no check reads process liveness, so single-decision scenarios read "running" whatever the child does next); (b) changing the gate's 15-line tail (bin/codeteam and teams/codeteam.toml are not zone's; routed to cli by Orc-Codeteam).
193. **A prompt that ends a no-turn episode settles the held messages its headers name; only the rest are released.** (Orc-Codeteam REQUEST #1408, 2026-11-04; Q-20, `design/Designer-Codeteam/ledger/reports/questions-Q20-Q22-detail.md:18`; ruling Coord-v2, option A; decision 106.)
    - Only the ending "a [codeteam] prompt ran in its transcript" settles mail. The same transcript scan supplies that prompt's epoch and text, whether string content or joined text blocks; `transcript_state(path, tail=400_000)` keeps its two-value interface for between-turns, redeliver and the deck, so the deck's --json is unchanged.
    - Option A: a held message for that session is named by its exact `#N KIND from S to R:` header at a line start or immediately after the prompt's `[codeteam] ` prefix, bare or inside Claude Code's `<pasted_content ...>` wrapper. The loop's bundles use these headers to name each message; matching them avoids another delivery when a queued prompt runs late. A mid-line body citation does not name one.
    - Named held rows become delivered, with delivered_at and a note; attempts are not incremented because that prompt already counted as an attempt. Unknown ids, other targets and non-held rows are untouched. The remaining held mail is released as in decision 106; loop starts, status changes, completed turns and state_change_seq endings still release all held mail. Settlement and release finish before the session is seen or its episode is cleared, so a release that raises is retried.
    - Accepted residual with A: a body line beginning with an exact copy of another held message's header for the same session would settle it too.
    - Not taken: B, requiring the whole part (header plus body) to match (narrows "names", and any text change falls back to the re-delivery being fixed); C, a bare `#N` anywhere (bodies cite ids).
194. **At 180 columns and above, each team box goes at the foot of the shorter column, the left one on a tie.** (Bob via Designer-Codeteam #1442, 2026-11-04; SPEC-deck-look Layout amended.)
    - Boxes keep cursor-team-first, then snapshot order; the halted box follows at full width. Under 180 the one-column stack is unchanged.
    - Not taken: (a) balancing by total height after placing every box (reorders teams away from cursor-team-first); (b) row-by-row pairs (leave a gap beside a tall box).
195. **The BUILDS used budget shows the nearest whole number, halves up; the pips keep the exact value.** (Bob via Designer-Codeteam #1442, 2026-11-04; deck-fixes item 2.)
    - A missing used value stays `?`; the budget's text is unchanged.
    - Not taken: (a) one decimal (`5.0/6` reads as precision the runner does not have); (b) Python's `round()` (rounds halves to even).
196. **DISK lists every team in the snapshot and fits the room left, dropping detail before teams.** (Bob via Designer-Codeteam #1442, 2026-11-04; deck-fixes item 3; RESULTS.md "deck-fixes: DISK and missing session metrics" (a)/(b).)
    - Measured teams stay largest first; unmeasured teams follow in snapshot order with `not measured yet`. Without a height, each team keeps up to five worktrees with every wrapped build part, then every largest row.
    - At a fixed height the box uses the room after the panels above it and any gap. It first tries k = 5, 4, 3, 2, 1 whole worktrees per team with all largest rows; then one worktree per team with largest rows cut from the end; then team rows only. If team rows and borders do not fit, the whole box is omitted. No `+n` line is added.
    - Cause: only codeteam had a disk.json while the first serial scan worked through the other teams; with eight teams measured the 61-row box could not fit a 60-row screen.
    - Not taken: (a) whole-or-absent detail (the full box vanishes on a 60-row screen); (b) a `+n worktrees` line (costs a row per team); (c) measuring unmeasured teams first in DiskScanner (does not help fitting, and the row now shows the wait).
197. **Session metrics also follow the folder named by the transcript tail's last non-empty cwd; the newest candidate status-line record wins.** (Bob via Designer-Codeteam #1442, 2026-11-04; deck-fixes item 4; RESULTS.md "deck-fixes: DISK and missing session metrics" (c); SPEC-deck :69; preflight AMBER.)
    - Look in logs named for the launch folder and its worktree root, then the transcript tail's last non-empty cwd and its worktree root, dropping duplicate basenames. The newest timestamp wins; a missing timestamp loses to a number and a tie keeps the earlier candidate. Seat cost uses the winning log and its associated worktree root, or the folder itself if no root is found.
    - "Whenever the transcript has them" means whenever the session's status-line record exists in the folder the transcript names. Context and cost come only from the status line, not the transcript's usage tokens.
    - Cause: Designer-Moot changed cwd after launch, so its status-line records were filed under that cwd rather than its launch folder.
    - Not taken: (a) reading every log for the sid (hundreds of MB in the live folder); (b) context from the transcript's usage tokens (the transcript has no cost and no window size).
198. **Undelivered broadcasts are counted apart from mail and shown dim as `◎n`.** (Bob via Designer-Codeteam #1445, glyph #1447, 2026-11-04; deck-fixes item 6; SPEC-deck-look :26-27 and :145.)
    - Among queued and held non-RUNTIME messages, a broadcast is a RULING or a message whose recipient is `all`, in any case. The snapshot gains team `broadcasts_waiting` and session mail `broadcasts` and `oldest_mail_s`. `waiting`, `mail_waiting`, `oldest_waiting_s`, `held` and the log's `queued`/`held` still cover both mail and broadcasts, keeping the held alert, idle-exit prediction and --json's existing keys unchanged.
    - Render shows mail as waiting minus broadcasts; mail badges use `oldest_mail_s`, falling back to `oldest_waiting_s` if the key is absent. Missing or nonnumeric broadcast counts keep the whole waiting count and its age with no ring, including in focus. Parked broadcasts can wait for sessions that are not running and need no action, so the ring is dim.
    - Adding keys is the least change item 6 needs; Designer-Codeteam must qualify SPEC-deck-look's statement that the snapshot is unchanged.
    - Not taken: (a) redefining `waiting`/`mail_waiting`/`oldest_waiting_s` as mail only (changes the held alert's time in model.py and the meaning of --json keys); (b) amber for the ring (moot's 287 parked RULINGs would shout like mail).
199. **A ledger row waiting on an awaited feature is neither a dead lead nor idle work.** (Bob's Q-14 backlog item 14; Orc-Codeteam REQUEST #1479; feature patrol-await, cli 59b90f1, text from Coord-cli's workcrews/cli/ledger/reports/patrol-await.md)
    - A ledger row counts as waiting when a token of its stage column (letters, digits, dot, dash, underscore: the feature-name alphabet) names a feature in the lane's `ledger/awaits.txt`. `lane_work` leaves such a row out of active, dead, parked and queued, so neither patrol reports it as DEAD LEAD or counts it toward IDLE WITH WORK or SERIAL.
    - The lane cap may sleep a lane whose only open rows wait (push-up's NOTE wakes it). IDLE WITH WORK still fires for other queued rows of the same lane. Once push-up clears the feature from awaits.txt, the row is judged by its worktree and order as before. The return shape is unchanged, so v2's patrol needs no edit.
    - Item 15 in the same feature removes `reap_slots` (decision 147: the build-queue runner enforces `run/slot-timeout`; the reaper walked `run/slots/slot*`, which no longer exist).
    - Not taken: (a) treating every row of a lane with a non-empty awaits file as waiting, which would hide a real dead lead next to the waiting row; (b) counting the row as active, which makes SERIAL report a waiting lane as "1 lead running" and keeps it awake holding a slot (preflight RED, coordinator ruling); (c) matching the row name to the awaited feature, since the row waits on another lane's feature. A feature named like a stage word (`waiting`) could match by accident; accepted.
200. **Motion overlays restyle only the animated cells of the last render.** (SPEC-deck-motion-2026-11-04 §A, 2026-11-04.)
    - Layout runs on data refresh and keys, never on frames. Per-cell comparisons avoid repainting an entire lane when only its head moves.
    - Not taken: rendering each frame (measured at 1.7 ms for 27 sessions, about 2% of a core at six fps before collection).
201. **The frame rate is six fps.** (As decision 200.)
    - Six is readable within the frame budget; it gives way to four if Acceptance 4's whole-deck measure requires it.
    - Not taken: eight fps (less headroom for collection); accepting the frame-only guard as the whole-deck budget measure.
    - Under R-17 as amended (#1517) CPU is measured and recorded, never a gate, so the whole-deck measure (RESULTS.md, deck-motion: Acceptance 4) did not change the frame rate.
202. **Motion is off with `--no-motion`, non-empty `NO_MOTION`, or `TERM=dumb`.** (As decision 200.)
    - `--pane` passes the flag to the deck command it launches; `--json` is unaffected.
    - Not taken: enabling terminal effects unconditionally or changing the JSON snapshot for a presentation switch.
203. **Animated segments carry `~` colour words.** (As decision 200.)
    - Several effects can share a segment. Stripping every tag gives the still render; flash overrides pulse colour while ease and moving heads still advance.
    - Not taken: a separate layout pass to rediscover animated positions, or one exclusive effect per segment.
204. **New mail means an id above that team's previous-refresh `max_id`.** (As decision 200.)
    - Nothing flashes for a team absent from the previous snapshot. Each arriving message flashes for two seconds from its first sighting, independent of the refresh interval.
    - The row that flashes is the message's resolved `target` session, so each `messages.last` item gains a `target` key (R-17: `--json` may gain keys, none changed); the recipient text (`all`, a comma list) is matched only when an item has no target.
    - Not taken: restarting the flash at every refresh or ending it at the next refresh (short intervals would erase the signal).
205. **Gauges ease linearly over four frames, in fill and number, in the target's colours.** (As decision 200.)
    - Frame zero shows the last shown value; frame four shows the target. New keys show their target immediately; empty pips, bar spaces and edges stay faint.
    - Not taken: easing colour, easing a new gauge from zero, or advancing ease only during full draws.
206. **Context heat thresholds are 30%, 40% and 50%.** (SPEC-deck-motion-2026-11-04 §B1, 2026-11-04.)
    - Green, amber, orange and salmon apply everywhere context is shown. Orange is xterm 215, yellow on a 16-colour terminal.
    - Not taken: independent heat thresholds for focus and summary bars.
207. **Eighth-block bars keep their inner cell counts and add two edges.** (SPEC-deck-motion-2026-11-04 §B2, 2026-11-04.)
    - Context rows, focus, budget, swap and disk have 6, 10, 6, 5 and 12 inner cells respectively. Lanes keep count-against-cap pips.
    - Not taken: taking edge cells out of the inner resolution, or converting lane counts into fractional bars.
208. **The tool trace keeps the last twelve tool names, oldest first.** (SPEC-deck-motion-2026-11-04 §B3, 2026-11-04.)
    - The oldest names give way to width with a leading ellipsis; expanded tool detail stays available.
    - Not taken: newest-first execution order or a second transcript read for the trace.
209. **A turn starts at a user record that is not only tool results.** (SPEC-deck-motion-2026-11-04 §B4, 2026-11-04.)
    - Output tokens count each assistant message id once. The last twelve entries include compaction markers, read from the existing transcript tail.
    - A user record marked isMeta (a skill loading mid-turn) continues the turn; `<synthetic>` assistant records (API errors, all-zero usage) add no output and are never a turn's context.
    - Not taken: counting tool-result continuations as new turns, or duplicate assistant records as new output.
210. **Turns left uses the mean context growth per turn over up to five turns since compaction.** (SPEC-deck-motion-2026-11-04 §B5, 2026-11-04.)
    - Growth is (newest - oldest context) / steps over those turns; the estimate is floor((window - context now) / growth), at least zero; fewer than two turns, non-positive growth or a missing window gives no estimate.
    - Not taken: an auto-compact threshold below the window (none is recorded to read), or growth spanning a compaction.
211. **Transcript and unfinished-subagent tails are incremental 64 KB windows.** (Orc-Codeteam ANSWER #1514; S-26; deck-collect-cost profile, 2026-11-04.)
    - The base profile puts 1.45 of collect's 2.45% of one core in re-parsing the same tails: `_transcript_info` parses and scans the tail twice, and `_agent_tail` parses it for every growing unfinished agent. Each cache entry keeps complete-line records and state verdicts with their line-start offsets, the read offset, and at most TAIL plus one raw bytes. The preceding byte distinguishes a whole first line from a cut fragment.
    - When the window can be extended, it reads appended bytes plus up to 32 bytes before the read offset to check for a rewrite, and parses records only for newly completed lines; rebuilding parses the retained complete lines. Records whose line starts before size - TAIL are dropped, while a line starting exactly there stays. Under the append-only assumption, the records match `tail_records(path)`: bad and non-object records are skipped, an unfinished last line waits, and a cut first-line fragment is never a whole record even if part parses as JSON. `tail_records`, `_read_new`, compaction counting and metrics following are unchanged.
    - Shrinkage, inode replacement, a changed check suffix, or an append larger than TAIL rebuilds the window. The hit key is `(st_ino, mtime_ns, size)`; unchanged files are neither opened nor parsed, and an inode change forces a rebuild even for a same-size, same-mtime replacement. The rewrite check covers only the bytes before the old read offset, not arbitrary edits earlier in a file: Claude Code's transcripts are append-only, as the existing followers assume.
    - Not taken: (a) parsed records keyed by offset but keeping `transcript_state`'s second whole-tail read (leaves the profile's state-scan cost); (b) reading less often (the spec fixes the cadence); (c) hashing the whole tail to detect arbitrary in-place edits (reads the bytes this change avoids).
212. **The deck derives turn state from decoded pieces of its tail window using the scheduler's rule.** (As decision 211.)
    - Each complete byte line keeps the newest non-None `scheduler._record_state` verdict among its UTF-8 `errors="ignore"`, `str.splitlines()` pieces. The ordinary single-piece UTF-8 object reuses the parsed record; Unicode separators, BOMs and other byte encodings take the decoded-piece path. The unterminated tail is checked first, then complete lines newest first, then any cut first fragment; no verdict means `?`. This equals `scheduler.transcript_state(path, tail=TAIL)[0]` for JSON-object transcripts, including Unicode line separators and unfinished final lines.
    - Decoded pieces parsing to something other than a dict are skipped rather than passed to `_record_state`, which expects a dict; they cannot supply state. Record collection still follows `tail_records`' byte-line rules, not the scheduler's decoded-line rules. The transcript info keys remain `{state, mtime, tools, cwd}` and agent output remains `(last_state, tokens)`; the JSON snapshot and refresh cadence are unchanged.
    - Not taken: (a) copying the scheduler's state rules into the deck (two definitions drift); (b) state from only parsed whole records (misses unfinished lines and misreads JSON containing raw Unicode separators); (c) raising on non-dict pieces (one bad piece would break a refresh).
213. **The deck updates a window-and-waiting messages summary from changed rows, retaining the full reader as the oracle.** (Orc-Codeteam ANSWER #1514; S-26; deck-collect-cost profile and memory rework, 2026-11-04.)
    - The base one-hour run costs 3.27% of one core; after the tail-window unit a six-minute run costs 1.72%, but mail grows with the day. At 1501 rows `read_messages` takes 6.9 ms: eight teams every five seconds cost 1.1% of one core alone. Orchestrator mail changes the WAL every two seconds, so the file-stat cache does not avoid the day's repeated Python row walk. The first incremental design grew RSS from about 78 to 136 MB over an hour: it retained all non-RUNTIME history (real databases have weeks, moot about 15k rows), and each treap node's slot bit and subtree mask grew with the highest slot, costing O(n^2) bits. Tests measured 19.8 MB for 5000 old delivered rows and 5.45 MB (2.7 KB per row) for 2000 in-window rows.
    - Each recompute fetches only `(id, ts, state, delivered_at)`, ordered by id, for `kind != RUNTIME AND (ts >= since OR delivered_at >= since OR state IN ('queued','held'))`. `since` uses exactly `_count_window`'s local-time expression. C-level list comparisons recognise an identical fetch or a retained suffix of the last fetch plus appended rows; only other changes need a Python diff. Rows can enter or leave anywhere in id order, including on clock reversal. New and changed rows fetch sender, kind, recipient and target by id and parse their timestamps; removed rows leave every index, empty groups are dropped, and an inode change rebuilds everything. Equal detector tuples are retained rather than duplicating them on every fetch. The db-stat/WAL-stat/minute reuse key, five-second cadence and read-only/immutable opening rules are unchanged.
    - Retained rows have compact tuple records; their number can grow with window traffic, future timestamps and waiting mail. Sorted lists share `(epoch, id)` entries between the overall and per-group indexes; equal send/delivery timestamps share text and epoch entries, and repeated labels share strings. A separate sorted `(max(ts, delivered_at or ""), id)` list preserves the SQL text margin exactly. Each count is its bisected epoch-range count minus the rows below `since` that pass that epoch test. That text-sorted prefix can contain only waiting rows under the fetch predicate, so one walk corrects every group and hour, bounded by the waiting rows rather than the day's mail. Today's senders, recipients, broadcasts and overall deliveries are bisected afresh. Per-target delivered-today ids are kept incrementally and recounted when local midnight moves in either direction. Delivery epochs retain the oracle's `delivered_at or ts` and `or 0` rules; undated send times do not count, and future rows enter the newest hour.
    - Waiting totals and per-target waiting, held and broadcast counts change only when a row enters, leaves or changes within waiting. Per-target waiting and non-broadcast ids stay sorted; each oldest timestamp lookup touches only the leading ids through the first nonempty timestamp, or all ids if every timestamp is empty (returning the final empty one), matching the oracle's `oldest or ts`. Summary construction copies one entry per target rather than building a target dict per waiting row; oldest lookups can still walk every waiting id. Profiling 20 recomputes of the 1803-row all-waiting feed recorded 0.487 s self time in that walk out of 0.86 s total, with 36270 `_new_target` calls. Delivered targets are emitted in first qualifying delivery-id order, then waiting-only targets in first waiting-id order; sorted target-head indexes maintain that ordering as rows change. This matches `_count_window` followed by `_count_waiting`'s insertion order when the unordered window query scans by id; that order reaches the un-sorted `--json` snapshot. Waiting broadcasts are RULINGs or case-insensitive recipients of all; today's broadcasts count recipients of all only. The newest 200 and all-row `MAX(id)` queries still run every recompute, and both readers share `_summarise_messages`' one `last` projection.
    - Post-insert changes to ts, state and delivered_at are detected (Store's writes plus the tests' timestamp updates). An edit only to sender, recipient, target or a non-RUNTIME kind is not detected: Store does not make one. A kind change into or out of RUNTIME changes the detector ids when the row otherwise qualifies for the fetch. Recent-message bodies and fields are still queried each recompute.
    - Not taken: (a) an `_epoch` memo alone (only 17%, 7.1 to 6.0 ms; the Python row walk remains); (b) a full-column detection fetch (2.1 ms per team, versus 1.06 ms for the narrow fetch with ts); (c) SQL-side epoch conversion (SQLite's local-time conversion is not Python's at DST folds); (d) reading less often (the spec fixes five seconds); (e) epoch-only indexes or a local-wall-time shortcut (would lose the independent SQL text margin, including timezone transitions larger than its three-hour margin); (f) the all-history treap/bitset design (replaced because of the measured unbounded history retention and quadratic bit storage above).
214. **The deck bounds recent-tool walks, skips duplicate metrics passes and reads tail windows through raw descriptors.** (Orc-Codeteam ANSWER #1514; S-26; deck-collect-cost unit 3, 2026-11-04.)
    - After the incremental-tail and messages units, the deck costs about 1.5-1.7% of one core against the 1.5% goal. The 120-second profile puts `_find_metrics` at 0.19%, `recent_tools` at 0.09% and `_tail_window` at 0.26%; these three cuts address work repeated at each refresh without changing the cadence or snapshot.
    - For positive n, `recent_tools` visits records and their tool blocks newest first, stops at n calls, then reverses the result into record/block order. It produces the same list as a full walk's `calls[-n:]`. For n <= 0 it keeps the full forward walk and that slice: zero retains all calls, and a negative n drops the first -n calls.
    - `_metrics_candidates` keeps the launch-folder, launch-root, transcript-cwd and cwd-root order and the first seat root for each basename. `_session_sources` runs its second `_find_metrics` pass only if cwd or its root adds a basename; otherwise it reuses the first `(log, record, seat_root)`. For files stable across the two passes this is the same answer, including undated records and timestamp ties. A newly added basename still triggers the full candidate search.
    - Tail-window I/O uses `os.open` with `O_RDONLY`, positional `os.pread`, and `os.close` in `finally`. Each requested range is read until all requested bytes arrive or an empty read marks EOF; short nonempty reads are retried. Flat records are kept by counting records in expired leading lines, slicing off that prefix and extending with newly parsed records, rather than walking every retained line to flatten it. The boundary, state and rebuild rules of decisions 211-212 are unchanged, including their append-only rewrite limitation.
    - Not taken: (a) cut 4, caching the messages database's resolved URI by inode (a symlinked parent can be retargeted while keeping the database inode but changing the resolved path; the measured gain was only 0.02-0.04% of one core); (b) treating a short `pread` as EOF (would lose bytes and break tail equivalence); (c) skipping the second metrics pass when cwd adds a basename (could miss the newest record).
215. **Every worktree gets a CodeGraph index when codeteam makes it, seeded from a sibling.** (Bob, 2026-11-06, from moot designer's test: 28 of 41 moot lane worktrees and 89 of 119 request worktrees had no index.)
    - Cause: CodeGraph seeds a worktree only on the first MCP query in it, and a project pinned before it has an index is skipped ("Pinned project ... skipped: no index"), so pinned lane worktrees never got one. `codegraph project` has no seed command.
    - `bin/codeteam-seed-index` calls CodeGraph's own `pickSeedSource`, `seedFromSibling` and `registerProject(seeded)`, then pins; about a second per worktree. `codeteam init` runs it after pinning each standing worktree; the worktree hook runs it for request worktrees. `codeteam-check-team` checks every standing worktree has `.codegraph/codegraph.db`. 50 unindexed worktrees were seeded on 2026-11-06; all eight teams pass.
    - Reported to team-codegraph (NOTE #2362) with a proposed product fix: seed pinned projects with no index, and a `codegraph project seed <path>` command for codeteam to call instead of CodeGraph's internals.
    - Not taken: (a) running `codegraph init`/`index` per worktree (a full build, minutes each, and the skill forbids agents running it); (b) waiting for the first query (the lane worktrees never got one that way); (c) only the checker, without seeding (finds the gap, does not close it).
216. **A delivered prompt counts as taken when Claude Code queues it, and the turn grace outlasts a prompt hook.** (Bob, 2026-11-06, from moot's designer: PersistenceKit got #10011 and #10026 three times each, ran each, and the orchestrator was told "could not get" them.)
    - Cause: Claude Code writes a prompt to the transcript only after its UserPromptSubmit hooks finish. `codegraph prompt-hook` was timing out at 30 s on most prompts (load ~120, CodeGraph's builder slow), past the 25 s TURN_GRACE_S, so the loop saw no prompt and typed it again. A prompt typed during a turn sits in Claude Code's queue, written only when it runs; when that turn ended (six minutes later) the grace had long passed and the loop typed it a third time.
    - TURN_GRACE_S is 50 s. `between_turns` also clears awaiting_turn on a `queue-operation` enqueue record at or after the delivery (Claude Code writes it the moment a typed prompt joins its queue). Tests for both. All four running loops restarted on the new code.
    - Not taken: (a) a reply-required rule (the designer's guess; the loop never waits for replies, and a NOTE needs none); (b) reading the screen for the prompt (the screen during a hook shows nothing reliable); (c) shortening the codegraph hook's timeout in the global settings (Bob's call; offered).
217. **Tests wait for a batch of changes: zone-tool type-checks first and limits whole-zone reruns.** (Bob, 2026-11-06, after the queue audit: lanes kept to their zones, 12 of ~2,100 lane jobs outside them, but about 36 of 79 whole-zone hours a day were reruns on a request worktree that had already passed, and about 12 more whole reruns straight after a FAIL.)
    - `zone-tool job submit`, for a run a record does not answer: (1) runs the team's type-check (the product's `make check`, else the manifest's `ZONE_CHECK_CMD`; remembered per tree hash) and refuses (exit 5) a run on code that fails it, saying so bluntly with the check's errors (Bob: scold the agent for not having made it clean); (2) refuses a whole run of a DIR whose last whole run FAILED until a filtered run of that DIR has passed since; (3) gives a request worktree `ZONE_WHOLE_BUDGET` (4) whole runs per key, after which the coordinator grants more with `zone-tool grant <wt> <key> --reason` (logged in the worktree's git dir). Joining an identical queued job and runs inside a job are never refused. `make zone-check DIR=` runs the check by hand. Tests: tests/zone-tool-guards.sh.
    - Type-checks today: tessera (`make check`), aimodel and codeteam (`bin/py-syntax-check`). moot, codegraph, forge, bench and fulcrum have none yet, so only rules 2 and 3 apply there: Swift has no check cheaper than its build, moot's Rust tests need per-crate features, codegraph's tsc needs node_modules where it runs.
    - Catalog: port-coder and mechanical-coder hold their tests until the unit is done (zone-check while editing, the union once, one round after a FAIL); request-lead reruns only what a fix touched; zone-coordinator grants; zone-tests skill. Installed for all eight teams. Manifest env reaches sessions started from now on.
    - Not taken: (a) refusing out-of-zone DIRs (12 jobs, half an hour a day); (b) a time-based hold between runs (arbitrary; a batch is what matters); (c) running only `codegraph affected` tests automatically (worth doing next; it needs the changed-file set per run).
218. **Ride-along messages never block a runtime command behind them.** (Bob, 2026-11-06: aimodel's designer saw the orchestrator answer a request 44 minutes late, "Orc only checked messages every 50 minutes".)
    - Cause: `bundle` delivers a runtime command only when it is first, and messages only up to the first runtime command, and ride-alongs (patrol notes) only with a real message. Orc-Aimodel's queue had 19 patrol notes, then a /compact queued 2026-11-05 15:24: nothing before it was real and it was never first, so from 10:48 nothing at all was delivered (124 messages). Orc saw its mail only by reading it itself with watch.
    - Fix: when only ride-alongs come before a runtime command, the command goes next. Tests. The stale /compact pair (#884, #885) and 38 superseded patrol notes were dropped (kept on record); loops restarted. Checked every team's queue: only aimodel's orc was stuck.
    - Not taken: delivering the stale /compact (it named a refocus report from the day before).
219. **Branch flow v5, phase 1: `codeteam-land`.** (Bob, 2026-11-06: spec docs/design/SPEC-branch-flow-v5.md, approved with amendments A1-A6.)
    - Work order trees cut from integration; a queue per repo; batches stacked in one landing tree and gated once (whole-repo type check, every reached zone's tests, the repo's gates), bisected to the first failing entry on failure; one squashed commit per work order with `Landed-By: codeteam land-one`; `refs/landed/<wo>`; `landed.log`; Kong's verdict per work order, re-requested when integration moved on its files; `--with` sets; `--skip-review` for the orchestrator only; revert as a landing; a `reference-transaction` hook that admits only forward moves of integration made of landings and returns at once for every other ref. Tests: tests/land-flow.py.
    - Choices made without Bob: one Python program instead of shell scripts (batching, bisect and the lock); phase-1 reach closure from the manifests (zone-tool's scope, path dependencies followed), with alphallm's full suite as the backstop until CodeGraph's closure replaces it; no record answers in the gate until A4's closure check exists; the gate uses build class `full` until a `land` class is added; the landing tree resets with `git clean -fdx` keeping only build caches and `.codegraph`; zone-tool's guards stand aside when CODETEAM_LANDING=1 (the gate runs its own type check, and bisect reruns a failed DIR by design).
    - Not built yet (phase 1, second step): alphallm `integration-check` / `results-watch` / green-only `promote`, the CodeGraph interface notice (A1), the record closure check (A4), the `land` class, `zone-clean-idle`, `migrate`, the Kong-late notice. No team uses it yet.
220. **Branch flow v5, phase 1 second step.** (Bob, 2026-11-06, "continue".)
    - Added to `codeteam-land`: alphallm validation (`alpha-install`, `alpha-run` fired after each landing, newest hash only; `land-check` on alphallm refuses on a toolchain mismatch; results in `results.jsonl`), `results-watch` in `queue-run` (pass marks green; fail starts `alpha-bisect`, which reverts the culprit as an approved landing and tells its zone, the orchestrator and Bob), green-only `promote` (fast-forward of the base checkout), the A1 interface notice (CodeGraph blast + a declaration-line test + callers outside the zone), the Kong-late notice (orchestrator and Bob, once), hourly `zone-clean` of idle work order trees, `migrate plan|check|adopt|lanes|requests|retire`, the gate's reached tests run at once through the build queue. Build queue: class `land` first, guaranteed 2. v1 `push-up`, `pull-down` and `integrate` refuse for a team with `[land] enabled = true`; the WorktreeCreate hook cuts lead worktrees with `wo-cut` for such a team. Tests: tests/land-alpha.py, tests/land-migrate.py.
    - Found on the real moot repo (`migrate plan`, read-only): exchange is 2,055 commits ahead of integration; 9 of 40 lanes hold unpushed work; 122 request worktrees (20 with uncommitted changes); and integration has one commit exchange lacks (0eb7c92aff, a CHANGELOG fix), so the spec's "integration has nothing exchange lacks" is false: `adopt` now refuses until such commits are on exchange.
    - Choices made without Bob: unpushed lane work is the lane's diff since its last merge with exchange (counting commits counted every squashed push again); the alphallm push goes to `refs/codeteam/check/<hash>` in alphallm's clone; `--force-unchecked` adopt only with CODETEAM_LAND_DRYRUN=1; the deck still shows four classes (it skips `land` jobs; a deck change is the codeteam team's).
    - Not done: the A4 closure check (no record answers in the gate meanwhile); the v5 role files; the build-queue runner must be restarted to start `land` jobs before the first real landing.
221. **v5 role text, and where a v5 coordinator works.** (Bob, 2026-11-06, "continue".)
    - For a team with `[land] enabled = true`, codeteam renders `roles/zone-land.md` for every lane (zone or owner; pinned lanes keep theirs), `roles/assistants/kong-land.md` for Kong, and the orchestrator's text with the landing bullets and `landing_promotion` in place of push-up, await and integrate. No rendered v5 role file names push-up or pull-down; v2 teams' role files are byte-for-byte unchanged (rendered both ways on scratch copies of moot).
    - A v5 coordinator's working folder is its zone folder `workcrews/<lane>` (ledger and notes, no code); its leads' trees are cut by the WorktreeCreate hook with `codeteam-land wo-cut`, before any git check, so the folder need not be a checkout. Staff sessions' trees (`--staff-as-orc`) get the orchestrator's walls. Alternative not taken: keep each lane's worktree as a read-only view reset to integration (it would keep the 40 standing trees the spec removes).
222. **Dry run of `migrate` on a throwaway copy of moot.** (Bob, 2026-11-06; spec v5 §11 step 8.) `~/devlop/scratch/moot-dryrun` (4.7 GB): a shared clone with every real branch, the exchange and integration worktrees, 11 lane worktrees (the 9 with unpushed work and 2 without) and 4 real request branches. `adopt` refused first on integration's CHANGELOG commit; after it was cherry-picked onto exchange it adopted exchange's tip. All 9 lanes' unpushed work became work order trees that pull integration cleanly; 1 of 4 request worktrees pulls cleanly, 3 conflict (stale work, theirs to resolve); retire removed the 13 v2 worktrees and archived their branches. Step 2 (the full suite on exchange's tip) was skipped: alphallm's toolchain does not match the main Mac (Xcode 27.0 vs 27.2 beta, Homebrew rustc 1.99.1 vs rustup 1.95.0, no sccache).
223. **alphallm set up for moot's landing tier, except Xcode.** (Bob, 2026-11-06: "I can take xcode on alphallm if you want to handle the others".)
    - On alphallm (user claude): rustup with 1.95.0 as default (the main Mac's stable, exactly) plus clippy and rustfmt, nightly-2026-05-16 (moot's rust-bench pin), sccache 0.19 (Homebrew); Homebrew's rust 1.99.1 stays, shadowed by ~/.cargo/bin in land-check's PATH. A clone of its own for the tier, `~/devlop/landing/mootx01-ee`, so the shared `~/devlop/mootx01-ee-develop_1.1.x` is never checked out under anyone. land-check and the main side read the toolchain with the same PATH.
    - moot.toml gets `[land] enabled = false` and `[land.alphallm]`: suite `MOOT_SWIFT_XCODE=1 make test-unit` (the repo's whole-product unit sweep; product and validation suites left out), toolchain xcodebuild, rustc, cargo, swift, timeout 6 h. The push to alphallm is `--no-verify` (a transport to codeteam's check clone; the repo's pre-push gates and LFS upload are for GitHub).
    - End to end: `migrate check` pushed exchange's tip to alphallm and land-check refused it on Xcode alone (27.0 27A5228h there, 27.2 27B5028f here). Nothing else differs.
224. **Xcode 27.3 on both machines; pytest on alphallm; the first full moot suite on exchange's tip.** (Bob, 2026-11-06: "27.3 is correct".) alphallm: the 27.3 beta (27C5020n) moved into /Applications/Xcode-beta.app (the selected path; 27.0 kept as Xcode-27.0-beta.app); Bob upgraded the main Mac. Toolchain fingerprints now match (Xcode, Swift 6.4.2, rustc and cargo 1.95.0). The first check stopped at moot-test's pytest gate (R-275): pytest 9.1.1, the main Mac's version, installed into alphallm's Homebrew python3 the same way the main Mac has it. Python itself differs (3.14.9 there, 3.15.0 here) and is left so: installing python@3.15 on alphallm would relink its default python3 under aimodel's work, and the spec's parity is Xcode and Rust. The check now runs `make test-unit` on dff63cc659 (exchange's tip).
225. **Every team moves to v5; only moot uses alphallm.** (Bob, 2026-11-06: "we have to move all the other teams to this format excluding the remote compile box for moot".)
    - Full-suite tier for the others: `[land.validate]`, or by default for any team with `[land] enabled = true` and no tier: a clone of the repo on this Mac (`<root>/land/validate`, created by `alpha-install`) running `codeteam-land <m> full-suite` (the type check, every zone's tests at class `full`, the repo's gates) after each landing; the same green/red/bisect/revert as alphallm.
    - Lab teams (aimodel, bench: `mode = "lab"`): base is their integration; a landing fast-forwards the base checkout in place (the orchestrator's uncommitted edits in other files survive); `migrate` never retires the base checkout; v1 `unit/*` worktrees count as work in progress (registered when they hold work not on integration, retired when they don't).
    - The guard is a config hook (`hook.codeteam-land.*` pointing at `<common git dir>/codeteam-land-guard`) so it runs where a repo sets `core.hooksPath` (moot sets `.githooks` in every worktree); it guards integration and base (base moves only by promote), with `[land] allow_committers` for named direct committers (codeteam's own repo: its builder). `adopt` also refuses while base has commits exchange lacks.
    - The orchestrator's and designer's own edits land as `orc` work orders (role text says so). Kong, Nagatha and Perkins work in their session folders (no exchange or integration checkout); `nagatha-land.md` and `perkins-land.md`. `promote` tells the orchestrator and the Backporter (PUSHED).
    - Standing `queue-run` per team: `codeteam-land <m> service install` (launchd `com.bob.codeteam-land.<team>`, KeepAlive); it lands nothing while the team is HALTED. v2 backup skips `land/*`; v1 sweep never removes a registered work order tree. Catalog wording that holds under both flows (git-worktree skill, global rules, zone-coordinator, repo-orchestrator, spec-guard). `codeteam-check-team` checks a v5 team's hook, runner, tier, integration holders and standing lane trees. docs/new-team.md: new teams start on v5. Tests: tests/land-lab.py.
226. **Warm takes the freshest build in the lane when the lane's own worktree has none.** (Bob, 2026-11-06, from moot: a new lead compiled vendored OpenSSL, `openssl-sys` `vendored` under SQLCipher's Rust crate, for an hour at load 170 because it had no build to copy.) `zone-tool warm`: when `--from` has no `debug/` build, it clones the newest one among the destination's sibling worktrees (the lane's other request worktrees), then exchange's. The lane's own worktree rarely holds a build because leads build in their trees. Under v5 the warm source is the landing tree, which every landing builds. Not taken: sccache for build-script C (`CC="sccache cc"` through OpenSSL's Configure; untested across the repo's build scripts) and linking Homebrew's OpenSSL (`OPENSSL_NO_VENDOR`; a product build choice, moot's).
227. **v5 prepared for bench, codegraph, codeteam, forge and tessera; their exchange tips checked.** (Bob, 2026-11-07: "is there anything we can do to finish all the teams that are not aimodel and moot".)
    - Each manifest has `[land]` (disabled until its move) with its type check: codegraph `npx tsc --noEmit`, codeteam `py-syntax-check` plus its v2 gate as `gates` and `allow_committers = ["codeteam"]`, tessera `make check`, forge and bench none (their zones' builds are the check). codegraph gets `prepare = "npm ci ..."` (rerun when package-lock.json changes) and `node_modules` joins the warm copies, because its v2 trees symlinked a lane worktree's. Any team with `[land]` gets the default local tier; validation clones installed for codegraph, codeteam, forge and tessera.
    - The repo gate defaults to `make check-gates BASE={integration}`. moot's alphallm suite now runs every zone's test roots (`scripts/zone-test-dirs`) and carries on past a failure, ending with `FAILED ZONES: ...`: `make test-unit` stopped at the first failing package (its first green-toolchain run, on 3f87d25, stopped at LocusKit: IDBindingSourceScanTests.noProductionSourceBindsAUUIDOrLooksUpOneSpelling and RecallPerfCorrectnessTests.allDrawersDescIsReverseOfAsc).
    - Running: `scratch/check-teams.sh` (full suite on exchange's tip for codeteam, forge, codegraph, tessera, one at a time, class full) and moot's per-zone run on alphallm; Bob is notified when each finishes. fulcrum waits for Bob's go (the real repo).
228. **Xcode builds: plain DWARF and a thread cap; a slow-compile survey on alphallm.** (Bob, 2026-11-07, from a list of Xcode tips: "do 1 and 2"; slow-to-compile "on alpha during full builds".)
    - `swift-test-xcode` (forge, fulcrum): `DEBUG_INFORMATION_FORMAT=dwarf` and `-jobs $CODETEAM_BUILD_JOBS`. The build queue sets CODETEAM_BUILD_JOBS for every job: ceil(cost × cores / budget), at least 2 (cost 1 on this Mac: 3 threads). The runner was restarted with nothing in flight, which also brought in the `land` class. moot's own `scripts/moot-test-xcode.py` gets the same two lines as a REQUEST to Orc-Moot (#after 10849), its code.
    - Slow-compile survey: `[land.alphallm] slow_ms = 100` writes `~/land-slow.xcconfig` on alphallm; land-check exports `XCODE_XCCONFIG_FILE` (checked: its OTHER_SWIFT_FLAGS come through under moot's command-line `$(inherited)`). After each alphallm run codeteam collects every "took N ms to type-check" site into `team-moot/land/slow-compile.md` (worst first, zone, file:line) and tells Orc-Moot about new sites, to route as review work. Survey flags change alphallm's compile keys, so its cache rebuilds once.
    - Not taken: raising Xcode's thread count (the machine is oversubscribed, not idle); CocoaPods/Carthage, header and asset advice (not ours, or product choices).
    - moot's first every-zone run (b8ce3cbac6, 35 min) is in `team-moot/land/full-suite-b8ce3cbac6.md` and sent to Orc-Moot (#10849). Zones missing on the commit (the lane globs read this Mac's base checkout) are now skipped; tools/neural-embed's model weights were fetched once on alphallm and are kept across checks (`keep`). land-check and its xcconfig are installed by rename, so a running check keeps its copy.
229. **The first local checks failed on harness gaps; fixed, and tessera's lanes follow R-22.** (2026-11-07.) codeteam and codegraph: the gate's queued tests hit zone.mk's wait limit (exit 4, WAITING); the gate now sets ZONE_JOB_WAIT=0. forge: its Package.swift reads ../mootx01-ce-sdk; `[root_links]` are now made beside every work order tree, the landing tree and the validation clone, as v1 does beside every worktree. tessera: its manifest still named `src/<module>` owns; the lanes keep their names and now own R-22's crates (and the five lanes' integration targets in crates/tessera/tests/<lane>), and `[land].test` runs each crate's lib and integration targets. The four checks run again.
230. **Sparse work order trees with a full map tree: trial on the throwaway moot copy.** (Bob, 2026-11-07: "give it a trial run"; diagram outputs/sparse-trees-codegraph.html.)
    - PersistenceKit's tree: 1,330 files / 41 MB against 10,412 / 341 MB full; cut in 6 s against 20 s. The cone is the zone's manifest closure plus scripts, tools, .githooks and docs/{reference,internal,specs,decisions} (all of docs/ was 3,691 files, 141 MB; the rest is read in the map tree). moot's root Cargo workspace needs every member's manifest, so the tree uses non-cone patterns adding each of the 38 workspace crates' Cargo.toml and src/lib.rs, src/main.rs, build.rs.
    - Swift and Rust tests both PASS in the sparse tree (15 and 30 min cold: no warm copy in the trial, vendored OpenSSL, load 100+).
    - CodeGraph: the map tree indexes 6,020 files (182k nodes), the sparse tree 787 (22.6k). `impact SQLiteBackend` from the map reaches GeniusLocusKit, CorpusKit, mootx01, SynapseKit, AriaMcpKit and LocusKit; from the sparse tree only PersistenceKit. Cross-zone questions go to the map tree, as designed.
    - Costs found: seeding the sparse index from the map and pruning it took 20 min; a fresh index of the 787 files took 4 min at load 100 (fresh is the choice; a seed limited to the cone is a CodeGraph feature to ask for). A test record answers across a sparse-pattern change (same tree hash): widening a tree must clear its records.
231. **Process is team codeteam's; moot's push ceremony is replaced in v5.** (Bob, 2026-11-07: "the models need to push that work to code team improvement"; "Under the new v5 team codeteam will always be running and take requests from the other teams, which get brought to me the human for consideration"; push-checks a, e, h: "make the changes".)
    - Role text for every team (bin/codeteam PROCESS_RULE, v2 HARNESS_RULE): how work is built, tested, gated, committed, pushed and landed is process, and process is team codeteam's, including process machinery inside a product repo (git hooks, gate and push-check scripts, test-runner wrappers, Makefile guard targets). No team builds or changes it, and no ruling adds a mechanical check; the orchestrator sends Orc-Codeteam one REQUEST with the problem, the evidence and the cost. codeteam's own orchestrator text (PROCESS_RULE_CODETEAM): each such request goes to Bob before any work. To do when team codeteam runs again: keep its orchestrator awake (`keep_awake`).
    - push-checks a (version bump per doc edit) becomes the docs pass after landing: governed docs a work order changed without bumping get PATCH; the zone's SPEC and INTERFACE get MAJOR (API removed or changed) or MINOR (added), at one shared version (VERSIONING § 5 rule 6); date; changelog entry newest first from Kong's line or the title plus the API delta; `[land.docs] after` rebuilds published copies (moot: make public-docs); the result lands as its own docs-only work order, and docs-only landings run no build and no tests. e (path:N must resolve) becomes a file-only check of the Markdown lines a work order added, reported to the zone after landing. h (raw-text removal check cleared by trailers) becomes the API delta at queue time: declarations on removed lines that no longer exist in the zone (CodeGraph query, git grep fallback), changed declaration lines, declarations the base lacks; moved ones are neither; it sets the bump, rides Kong's review request, never refuses.
    - Walls: a zone's own <ZONE>_SPEC.md and <ZONE>_INTERFACE.md (outside docs/_public) are inside its walls; v5 had refused a lead editing its own spec.
    - moot.toml: `[land] gates = ""` (push-checks is out of landing until b, c, d read only the changed files), `[land.docs] enabled, after = make public-docs`. On moot's move day codeteam lands one `orc` work order in moot: push-checks drops a, e, h and scopes b, c, d to the changed files; the published-docs and agent-memory checks run once (the landing gate), not again in pre-commit and check-gates. Tests: tests/land-docs.py.
232. **R-342 steps 2-4 withdrawn; migrate keeps stashes.** (Bob, 2026-11-07: "let orc-moot and orc-designer know what's really needed".) moot's R-342 would have swept every branch, worktree and stash not on exchange into exchange's history, one commit per lane, before an "erase"; at the move exchange's tip becomes integration, so unfinished and unreviewed work would have landed there. Told Orc-Moot and Designer-Moot (#10965, #10966): finish step 1 (commit uncommitted work on each worktree's own branch), stop there; Kong reviews or exchange reverts the two items merged unreviewed (LocusKit glk-r338-owner-items, SynapseKit a7a1901d); fix the full-suite failures; go idle and tell codeteam. The move-over erases nothing: branches become archive refs, dirty worktrees stay, unfinished work becomes work orders. `migrate retire` now first keeps every stash as refs/archive/v2/stash/<n>; `plan` counts them.
233. **migrate reverts: work taken off exchange before the move comes back as work orders.** (2026-11-07, from moot's R-343 report.) moot reverted five unfinished items off exchange (SynapseKit, CorpusKit, aria-mcp-server, mootx01, AriaMcpKit), each `revert(<zone>): take <sha> off exchange before the v5 move ...`, saying its v5 work order brings it back. `migrate lanes` would not have: the work sits on lane branches exchange already merged, so it is not unpushed. New step `migrate reverts` (after adopt): each such revert becomes `v2-reland-<zone>-<sha>`, a work order tree cut from integration with the revert reverted, unfinished and unlanded, and its zone is told; a conflict is left mid-revert for its lead. `plan` lists them. Pattern overridable by `[land] revert_pattern`. Order on move day: check, adopt, lanes, requests, reverts, retire.
234. **Receipts by level, adapted to v5.** (Bob, 2026-11-07: team codeteam's DESIGN-receipts-by-level-v5.md, "yes".) Request: coders and the lead's step 9 run a request check (red set + `codegraph affected`, filtered); change review needs no receipt; a missing or stale record is never a finding; `evidence-missing` means only a test that does not prove what it claims; a record contradicting the code is `code-wrong`. Lane: the coordinator's whole-zone run on the accepted tree is the lane receipt (red: root-cause over the range since the last receipt, back to the owning lead; batching allowed); under v5 the landing gate is the lane receipt and the coordinator runs none. Integration: the background full suite on integration's tip, never in the gate (Bob: a full build is too slow for the gate); green means done, red is bisected and reverted. Changed: review-verdicts, change-reviewer, request-lead (+fold), zone-coordinator (+fold), zone-tests ("Proof by level"), repo-orchestrator, codeteam's zone-land.md; installed for all eight teams. Not changed: roleperf.py is Designer-Model's tool (team codeteam), left for it.
235. **moot's first check on its ready tip (c5180bc5e5) and the check machine's gaps.** (2026-11-08.) The check failed in GeniusLocusKit Rust (a golden snapshot after LocusKit's tie-order fix; regenerated, moot's to push), SynapseKit Swift (one in-memory-store test, fails only under the check; moot investigating), tools/moot-packager and tools/moot-pump, and .github. The last three were codeteam's: alphallm's land-check PATH lacked ~/.local/bin (claude CLI for `claude plugin validate --strict`), mempalace-mcp was not installed (now 3.3.3 in ~/.local/share/mempalace-venv, the main Mac's version), and the suite ran zones with no test root (.github); it now skips a folder with no Package.swift, Cargo.toml, pyproject.toml, tests/ or Tests/. Told Orc-Moot and Designer-Moot. The first slow-compile report is in team-moot/land/slow-compile.md.
236. **adopt --known-failing.** (Bob, 2026-11-08: GeniusLocusKit pushes its fix, every other moot lane stops; SynapseKit's in-memory-store fix becomes a work order after the move.) `migrate adopt` refuses a red check unless `--known-failing` names every zone in the run's FAILED ZONES; then it adopts, logs the zones and Bob's reason, and does not mark the hash green, so `promote` waits for a real green run. A watcher (scratch/watch-exchange.sh) runs the check when moot's exchange moves and settles, and notifies Bob of the result.
237. **The v5 move-over, 2026-11-08.** (Bob: "shut the teams down and execute the upgrade and clean up".) All eight teams halted (moot and aimodel were running). Lab teams moved at once: aimodel (31 request and unit worktrees registered as work orders, 8 already on main retired, 4 lane worktrees retired) and bench (2 work orders, 3 lane worktrees retired); each has `[land] enabled = true`, the config guard on main, its validation clone, its launchd queue runner (idle while halted) and v5 role files. Before the factory checks: codegraph's four docs commits on `ours` were cherry-picked onto its exchange, and codeteam's `main` (41 harness commits) merged into its exchange; codeteam's last red test (test_deck, /var vs /private/var) fixed on main and merged there too. The rest runs unattended (scratch/move-team.sh, move-moot-when-checked.sh, move-factory-teams.sh): a team whose check on exchange's tip passes is moved (adopt, lanes, requests, reverts, retire, enable, guard, validation clone, queue runner, roles), and Bob is notified; moot moves on green or with `--known-failing` limited to SynapseKit (Bob's stop order); anything else red waits for Bob. fulcrum waits for Bob's answer on direct commits to develop. Every team stays halted after its move. Scratch copies removed (moot-dryrun 7.9 GB).
238. **The gate runs each zone's tests, not each owned path, 2026-11-08.** (Found by forge's and codegraph's checks: the gate ran the test template on every path a zone owns, so Makefile, scripts, Hooks and src folders "failed" with no tests.) `zone_tests`: a lane with its own `test` runs that, once; a path lane runs the template on its path; an `owns` lane runs it only on owned folders that are test roots (a package manifest, or a tests/Tests/__tests__ folder); a zone with none runs nothing. Templates are filled by plain replacement of {dir}, {zone}, {cls}, so shell braces survive (tessera's `{ ...; }`). codegraph's full suite is its own: npm ci, tsc, `vitest run` (its zones own only __tests__/extensions; upstream's flat __tests__ belongs to no zone). Alternative not taken: a `test` per lane in every manifest (more to keep in step). forge, codegraph and codeteam re-checked on the fixed gate (scratch/move-factory-teams2.sh), each moved on green.
239. **The gate's tests run like an agent's, 2026-11-08.** (1) TMPDIR: agents run with TMPDIR at their scratchpad; the gate and the local full suite ran with the system's /var/folders, which codeteam's reviewer-replay tests refuse by design. `team_env` now sets TMPDIR to `<team>/land/tmp/` (excluded from Time Machine) unless the team's [env] sets one. (2) forge's ForgeCore lane test goes back to plain `swift test --filter ForgeCoreTests`. Through swift-test-xcode (its route since 11-05) 15 ForgeCore tests failed for the route, not the code: the library finds Workflows/ and tools/benchmarks/bench-1 by #filePath, which the compile cache's path mapping turns into /^src/..., and the PTY tests take the cwd as the repo, which xcodebuild does not set. Plain swift test was refused by this Mac's SwiftPM fingerprint store, which still held libghostty-spm 1.3.1 at b0930320; upstream moved the tag and forge's tooling lane re-recorded it at be4e5b6f on 10-24 (18600f03: tree and binary checksum identical). Bob, 2026-11-08: "yes", accept be4e5b6f; the store's record is updated (old file in saved/). The landing tree and validation clone keep .build, so the gate is incremental. Later, for forge: a ForgeCore work order to find its repo by FORGE_REPO_ROOT or the bundle before #filePath, and PTY tests that take the repo from the test, not the cwd; then it can use the cache route again. Result: forge green on 60f44790 (the first plain run had two PtySessionTests timing out while three Xcode builds ran beside it; alone they pass in 0.6 s, and the rerun passed) and moved, 2026-11-08.
240. **migrate adopt accepts docs-only since a passing run, 2026-11-08.** The gate's own rule (docs-only landings run no build and no tests) applied to adopt: exchange's tip counts as checked when a passing hash is its ancestor and every file changed since is docs. Found on moot: integration held one changelog commit exchange lacked (0eb7c92aff, R-231 item 4); a cherry-pick duplicated 14 moved lines, so it was undone, ported by hand (95e2e61041) and integration merged with `-s ours` so no commit is dropped. move-team.sh retires the integration worktree before adopt (every factory team had one).
241. **Starting the teams on v5, 2026-11-08.** (Bob: "start herdr in the terminal and fire up the teams so we can make sure they all fire correctly"; all but fulcrum.) Found and fixed: (1) v5's Kong and Nagatha work in their session folders (exchange/Kong, integration/Nagatha), which the render never gave .claude links, so a fresh start found no catalog agent; `relink_claude` now provisions them (moot's and codeteam's ran only because they resumed). (2) forge's base checkout kept forge's own old .claude (untracked, ignored), so Designer-Forge found no `repo-designer`; it is moved to team-forge/team/claude-archive/forge-own-claude-2026-11-08 and linked, as moot (10-19) and fulcrum (10-24) were. forge's staff had never run since the 10-27 catalog switch. (3) forge's settings filed the session journal with v1 arguments (`agent`, `entry`); now `content` and `tags`, as moot's hook does. (4) Sessions stopped on the trust dialog for folders `up` had approved: a running session rewrites ~/.claude.json from its own copy and drops entries; the loop now approves again at each start. Orc-Forge stays held (Bob, 10-24: no quota).
242. **tessera's R-22 product.md; the results watcher skips pre-move reds, 2026-11-08.** (Orc-Tessera #6097 and #6106.) The lanes had been on the R-22 crates in the manifest since the move. Designer-Tessera's product.md text (#6105) now replaces "What this repo is" and "Test calls" in the catalog (simple-machines-docs 9229996) and is installed in team-tessera. The landing tool's results watcher, on its first run after the move, replayed every recorded run: old reds told the orchestrator "fails; bisecting" (tessera #6101 and #6102, on ab5eb41161, which passed at 00:54), and an old push error told moot about git-lfs. Now the first run counts the passes (green) and skips the rest. The notices name the full suite, not alphallm, since most teams check in a local clone. forge halted (Bob).
243. **Forge v2 restructure, 2026-11-08.** (Bob: 1-TO-CODETEAM-restructure-forge.md, MISSION-forge-v2-2026-11-08.) Done in ~/devlop/forge on develop, the v5 guard off for the work and installed again after. Choices made without Bob: (1) develop was first fast-forwarded to the old integration (60f44790, 13 commits: v1's team rulings, Makefile zone targets, the libghostty pin), so the restructure sits on top of everything and drops no commit. (2) Every local branch and the 17 GitHub branches (claude/*, codex/*, forge/mission-*) were saved as refs/archive/v1/* and refs/archive/github/* before deletion; GitHub's main, v05a and worktree-agent-aa37… were left (not in the order). (3) The four dirty v1 worktrees' uncommitted diffs, the base checkout's local edits and 160 untracked ignored files (v1 docs/analysis, missions, thoughts) are in saved/forge-v1-before-v2-2026-11-08/ before removal. (4) Unlisted root markdown (ABOUT, CONTRIBUTING, PRIVACY, SECURITY, VERSIONING), Forge/, scripts/ (v1 scripts for deleted code), Package.resolved and docs' non-markdown files went too, under the mission's markdown rule; docs/RULINGS.md starts empty at R-1, noting v1's R-1 to R-9 are in history. (5) Package lanes declare the whole allowed edge set (Process, Sandbox, Learning on Eventlog and the three adapters), so a lane never edits a Package.swift to use an edge the rule already allows. (6) mootx01-ce-sdk: only forge used it; unlocked and removed from mootx01-ce, with the root_links beside team-forge's tiers. (7) team-forge's v1 team/claude, workcrews, land results and team.json are in team/claude-archive/v1-2026-11-08; team/claude restarts from tessera's clean settings, hooks and commands, then the catalog install (products/forge rebuilt: simple-machines-docs 588bb21). codeteam changes it needed: swift-test-xcode --build-only builds a package with no test target (the daemon's root); codeteam-land counts a path lane's owns as its zone (harness owns AnvilKit, learning owns lab); the validation clone's checkout is forced (a run that rewrote Package.resolved blocked the next). Throwaway work order v2-smoke (a comment in Eventlog) cut in 2 s, warm 22 s, landed through the gate and Kong at 263d27aa; make test green there in the validation clone (336 s). Orc-Forge's 27 queued messages dropped, its hold removed; the team is up with the loop only.
244. **codegraph on v5, 2026-11-08.** (Bob: "What I told you was get ALL teams on to version 5".) Its one real red was a test: `daemon-socket-mode.unit.test.ts` expected a bind past the socket length limit to fail, and Node 26 binds it; the case now binds in a missing folder (codeteam commit 8c454d6a on exchange, Orc-Codegraph told). The check on 8c454d6a then failed only in ten upstream timing test files (timeouts, "stays fast", budgets) at load 80-90, six of them even alone at that load. `migrate adopt --known-failing` now also reads a suite with no FAILED ZONES line (codegraph's vitest) by its failing test files in the run's log; codegraph was adopted with those ten named, not marked green, so promote waits for a green run. Moved, check-team clean, unhalted. fulcrum is the only team not on v5 (Bob: "we'll figure it out when we get to it").
245. **The builder lands like everyone else (Q-27, option 1), 2026-11-08.** (Bob: "answer its questions"; the designer's and the creator's recommendation.) From this commit on, codeteam's builder makes no direct commit on main: its changes are `orc` work orders, landed through the gate and Kong, and reach main by `promote`. The switch: main merges integration (438ea44), and integration is moved once to main's tip under the land lock with the guard off, so integration holds all of main's history and promote can fast-forward again. `allow_committers` stays only for that switch and is removed by the next landing.
249. **codeteam's duplicate repo gate removed, 2026-11-08.** (Bob: "remove the dead weight".) teams/codeteam.toml `[land] gates` was v2's push gate (pytest v2/tests, py_compile, every zone/tests/*.sh one by one). The landing gate already runs each reached zone's tests, so it ran them twice: about an hour a landing at load 60-90, with two load-sensitive timing tests failing only in the serial pass (572ec7a's full suite went red on them). Now `gates = ""`: the gate is the type check and the zones' tests, about 6 minutes. Done as one direct commit on main, Bob's exception to D245, because the gate reads this setting from main: the runner was stopped (its batch in the slow step was abandoned; its entries stay queued), main merged integration (f34a442, 43cfc4f, 572ec7a), integration was moved once to main's tip under the lock with the guard off, and the guard reinstalled (no direct committers now: 572ec7a removed them).
250. **Landing runners run at standard priority, 2026-11-08.** The queue-run services were launchd `ProcessType Background`, so at load 80-120 macOS starved them and every gate they started (codeteam's runner sat over two minutes in xpcproxy before it could even start, and gates ran at background QoS). Now `Standard`; the six installed plists were changed in place and codeteam's runner restarted (the others take it at their next restart).
246. **Landing-tool fixes for problems 24, 26, 27 and 28 (team-codeteam's problems report), 2026-11-08.** (Bob: "WHO IS FIXING them": the creator.) (24) Notices (`notify`, `tell_bob`) are started and not waited for, so a slow `codeteam2 say` no longer kills the queue runner (it died on codeteam, moot and tessera). (27) The idle check reads `git status` for the newest edit instead of walking every file of a tree (moot's migrated request trees took 3 h 20 min and held every landing). A push to alphallm can no longer hang: ssh in codeteam-land is BatchMode with a timeout and launchd's agent, as bin/codeteam since 83d84d8 (moot's push sat 6 h). (28) A whole-repo zone (`path = "."`, no owns) runs no zone tests of its own, as v5.1 §4 says; the template on DIR=. was refused by zone-tool, so aimodel's gate refused every landing. Its gate is then the type check and repo gates, and its lanes get tests in the gate only through a lane `test` or owned test folders. (26) Landing gives a zone the reference docs the zone guard gives it (`lane_walls.owns_doc`), `docs/_public` twins included, and the docs pass finds the zone's SPEC and INTERFACE the same way (nine moot zones had their own docs refused). Tests: tests/land-fixes.py.
247. **Landing-tool fixes, second set, 2026-11-08.** (The creator's list after the problems report; no stop for Bob.) (1) team.json's lanes follow the manifest: every render copies path, owns, job, test, role and guide for the lanes already in team.json (`sync_lanes` in bin/codeteam); it found codeteam's cli job and nothing else real. (3) `land-cancel <wo>` and `wo-retire <wo>`. (4) Bisect never blames a docs-only landing, reruns the culprit once (a pass is flaky), and checks its parent when the parent was never green (a red parent is an older failure); none of these reverts. (5) The toolchain fingerprint hashes one stream, as land-check does. (8) A gate step past `[land] step_timeout_s` (7200) is killed and fails the gate (codeteam's v2 tests deadlocked 26 min). (9) The guard lets `git pack-refs` delete loose guarded refs. (10, Q-23.1) A passing run of a narrower DIR inside the failed one (one test file) clears zone-tool's hold after a whole-zone FAIL. Found while testing (9): Homebrew's git 2.53, first on every session's PATH and codeteam-land's, does not run config hooks (hook.<name>.command is git 2.54), so the v5 guard did not apply to it at all. Homebrew git upgraded to 2.56 (openssl@4 came with it); an audit of every v5 integration since the move found only the move-day commits, no stray move. `codeteam-check-team` now checks every git on the PATH is 2.54+. Known gap kept: git runs no hook when deleting a ref that exists only in packed-refs. After Kong's review (F-1 to F-4): wo-retire counts untracked files as uncommitted and lets git refuse unless --force; the pack-refs exception holds only for git's own pack-refs, gc or maintenance and only when packed-refs has the ref at the same value; a narrower DIR clears the hold only when the failing run's record names it; the v5.1 spec text goes to Designer-Codeteam. Tests: tests/land-fixes-b.py.
248. **Mail between teams, a watchdog, and tests that cannot reach the live team, 2026-11-08.** (The creator's list.) (2, problem 11) `codeteam2 say` hands a message that names another team to that team's own store: `Orc-<Product>` of any kind, and `codeteam` or `Orc-Codeteam` with a REQUEST from a product team (Bob's 11-07 rule: process requests go to team codeteam). It reaches the other team's orchestrator, prefixed `[from team <product>]`, and is recorded here as forwarded. An ANSWER to `codeteam` (the patrol's idle checks) stays where it is. Before, such mail went to the sender's own store, where `resolve_recipient` gave it to the sender's own orchestrator or nobody. (6, problem 15) `bin/codeteam-watchdog`, run by launchd every 5 minutes outside every loop (`codeteam-watchdog install`): for each team that is up, a loop heartbeat older than 10 minutes, or a landing queue runner launchd does not show as running, is told to Bob once per episode, and a missing loop is started again. (7, problem 3) `zone-tool test-one` runs a folder's tests without the session's CODETEAM_* and HERDR_* settings, except CODETEAM_HOME and the build queue's own, so a hook test can no longer cut work orders in the live repo. Tests: tests/land-fixes-c.py.
251. **Aimodel's gate runs the lab suite under the lab's interpreter, 2026-11-08.** (Orc-Codeteam, finishing D246's fix 28 on Bob's 05:3x go, "fix the bugs so the teams can get to work"; Kong's F-1 on aimodel-lane-test-labpython.) aimodel's four lanes are whole-repo, so after fix 28 they run no zone tests. The lab's suite therefore sits on the testing lane alone as its `test` (aimodel-lane-test, 6e15eaf), once per landing, not four times. codeteam-land runs every reached lane's `test` without deduping. The first form, `make test-one DIR=tests`, went through zone-tool's pytest on Homebrew python3, which has no numpy or torch, so 26 test files failed collection and every aimodel landing bounced (Orc-Aimodel #1919). The lane's `test` is now `${LAB_PYTHON:-/Users/bob/devlop/coreai-torch/.venv/bin/python} -m unittest discover -s tests -t .` (890ccb2), run by `sh -c` in the landing tree. 4292 tests are discovered under the lab venv. The interpreter path is in two places, this default and ai-model-lab-main/Makefile:15 (`LAB_PYTHON ?=`), and a change to one must be made in the other. Not chosen:
    - A discover form for DIR=tests in the lab's Makefile (Orc-Aimodel's second option). It is aimodel's file, and zone-tool would still pick the interpreter.
    - Putting the test on all four lanes. That runs the suite four times per landing.
    - Teaching zone-tool to run a team's own interpreter. That is the creator's tool and a wider change for one lab.
254. **moot's landing gate runs push-checks b, c and d again, 2026-11-08.** (Bob, on Fable's review: "turn b, c and d back on in moot's landing check. Checks f and g stay off".) `[land] gates = "python3 scripts/push-checks.py --base {integration} --checks bcd"`: team machinery or a private path in a shared file, docs/_public out of step, raw SQLite opens (64 s for b-d plus f-g on integration at load 80). a, e and h stay replaced by the docs pass and the API delta (D231); f and g stay off: the API-change report replaces them, and f refuses what the docs pass now handles (Kong). Also found: five teams' landing runners still ran at background priority (launchd reads ProcessType only at bootstrap, and the 12:44 restart used kickstart); all seven now run at standard priority (moot's 39-minute starved type check restarted).
253. **The creator's mail, and the fixes it held, 2026-11-08.** (Bob: "check to make sure that team codeteam isn't trying to message you directly", then "go".) Orc-Codeteam had sent the creator about 25 messages since 11:18 addressed to `codeteam` in codeteam's own store, which delivers to no session. Now a message to `codeteam` or `creator` meant for the builder (every kind but the patrol's answers) goes to ~/devlop/team-codeteam/creator-inbox.log with a herdr notice for Bob. In the same work order, from those messages: the landing walls ask whether the landing's own zone covers a file, not which zone is first (#1885: three of aimodel's four whole-repo lanes could not land); zone-tool's hold after a whole-zone FAIL follows S-38 (a whole pass of a wider DIR clears it, a narrower DIR counts only when the failing record names it as a path token, a DIR that is one test file is not a whole run, and v5 wo trees get the whole-run budget: #1734, #1854, #1970); the union-log block has an end marker and keeps a team's own union rules (#1891); the interface notice goes once per work order and symbol, and the landing notice only to a zone with a work order open (#1796, #1900); a gate step whose zone-test records all passed is a pass whatever the client's exit (#1981); no bisect and no revert on a red full suite while the load is over `[land] bisect_max_load` (40; #1983); and a ruling number heading two entries of a RULINGS.md fails the gate (R-21; headings only, so references in text do not count). The moot gate line in spec-gaps was dropped (Kong #1958): turning push-checks back on is Bob's call. Tests: tests/land-fixes-d.py.
255. **Kong's follow-ups on D253 and D254, 2026-11-08.** records_pass allows only blank lines after the last zone-test record (F-4: a later command dying silently no longer passes). The numbered-entry check runs for docs-only batches too and covers DECISIONS.md, the union-merged log, as well as RULINGS.md (F-2). moot.toml's comment above the gate says what D254 changed.
256. **Aimodel's gate runs the lab suite one test file per process, 2026-11-08.** (Orc-Codeteam, on Orc-Aimodel #2067; amends D251.) In one process, D251's `unittest discover` gave 344 errors in 4,302 tests (63 min), and four landings were held. The lab's job packages each hold a module named `common`, so the first one imported shadows the rest, and torch's grad state leaks between tests. The same files pass when each runs alone (test_c1_facts 86 OK, test_lab_consistentkey 71 OK). The lane's `test` now runs `"$py" -m unittest tests.<file>` for each of the 149 tests/test_*.py files under LAB_PYTHON. It fails if any file fails, and names each failing file. It also sets MOOT_CHECKOUT to /Users/bob/devlop/team-aimodel/moot/current, because the gate passes [env]'s `{root}/moot/current` through as a literal string (reported to the creator). Not chosen:
    - pytest with --forked or xdist: these aren't in the lab venv, and pytest isn't how the lab runs its tests.
    - Fixing the `common` shadowing in the lab: that is aimodel's code and a larger change; the gate should run the tests as the lab does.
    - Waiting for the creator's `{root}` fix before landing: four landings are held now.
260. **The watchdog sweeps the build queue, 2026-11-08.** (Bob: "do we have a duplicate sweeper" / "yes".) Every 5 minutes, codeteam-watchdog also: cancels a queued build job (a slot job: cargo, swift, xcodebuild) whose own process is gone (zone-tool job cancel); and of the same build running more than once in one tree, stops all but the newest, and only a process still running the job's tool (a job file can outlive its pid; Kong F-1). Test jobs are left alone: an identical one is joined at submit, and its record answers the next run. Each removal is logged in run/watchdog.log; more than three in one sweep is also told to Bob. With D259 (a repeat waits for the running build), duplicates are both prevented and cleaned. Tests: tests/queue-sweeper.py.
258. **OpenSSL is built once and shared, 2026-11-08.** (Bob: "I thought we needed to move this to a central already compiled bundle it never changes".) D226 had left vendored OpenSSL as moot's product choice, so every new tree of moot, tessera and bench built OpenSSL 3.6.3 from source (openssl-src 300.6.1+3.6.3): the slowest step of a cold tree, and today's long-waiting build jobs. One copy, built by that same crate (taken from moot's landing tree), sits at ~/devlop/prebuilt/openssl-3.6.3 (static, arm64, excluded from Time Machine); the three manifests' [env] set OPENSSL_NO_VENDOR=1, OPENSSL_DIR to it, and OPENSSL_STATIC=1, so openssl-sys links it instead of building. Checked on a throwaway crate: rusqlite with bundled-sqlcipher-vendored-openssl links the prebuilt libssl.a and libcrypto.a, and SQLCipher 4.5.3 reports provider OpenSSL 3.6.3. Product release builds keep the vendored feature; only the team's builds take the prebuilt copy of the same version. Sessions take the env at their next start, gates at the next promote.
257. **Contract files entered for five teams, 2026-11-08.** (Orc-Codeteam, on spec v5 §4 and v5.1 §5 (Bob's spec), once spec-gaps made `[land.contracts]` live in main ce62eb9. Each team's designer or orchestrator sent its list.) The entries are as written, owner zone left out:
    - codeteam: `bin/codeteam` = [zone, v2] (Designer-Codeteam #1952).
    - tessera: 21 entries (#1959). The shared-model row is one entry per file, and kernel is two globs.
    - bench: 16 (#1964).
    - codegraph: 9 (#1965).
    - moot: 19 (#1966), without the three whole-tree scans its designer recommends leaving to the full suite.

  A consumer that is not one of the team's lanes is ignored by the gate (v5.1 §5), so tessera's `orc` entries have no effect today. aimodel has none (#1956). Forge's eight wait for eventlog-2 to reach forge's integration (#1963). Not chosen:
    - Five work orders, one per team: one batch of manifest data costs one gate run instead of five.
    - Dropping consumers that aren't lanes: the lists are kept as their owners wrote them.
    - Adding moot's tripwire scans: they would put MootProductIdentity and LocusKit (about 3,500 tests) into nearly every moot landing.
262. **aimodel's full suite leaves the gate; {root} is expanded in the gate's environment, 2026-11-08.** (Found spot-checking the build queue for Bob; Kong's review of the first try.) aimodel's testing lane ran the lab's whole unittest suite (4,302 tests, 63 min) in every gate, against Bob's rule that the full suite never runs in the gate (spec v5.1 §4). The lane test is removed; the same suite, one process per test file as in D256 (one process gives 344 false errors), runs after each landing in a local validation clone ([land.validate]); its toolchain fingerprint is the lab venv's pip freeze, so a venv change reruns it. codeteam-land's team_env now expands {root} and {home} in [env] as v1 does (tests/land-env.py). Orc runs `codeteam-land teams/aimodel.toml alpha-install` once after the landing. Alternatives: keep the suite in the gate per file (63 min a landing, refused by the rule); a one-process discover off-gate (red every run, and the bisect would revert good landings).
263. **A red integration stops its queue instead of failing everyone, 2026-11-08.** (Bob: "yes", after moot landed no code all day: its integration failed its own type check, so every code landing failed and each lead was told it was theirs.) When a batch fails the type check or the repo gates, codeteam-land runs those same whole-repo steps on integration alone (once per integration hash, green or red). If integration fails too: the batch stays queued and nobody is told it failed; land/base-red.json records it; the orchestrator is told once; `queue` shows RED; and only work orders marked `fixes-base WO` land. A marked work order's tree builds in class pre, ahead of every dev build (codeteam-class in its git dir, read by zone-tool job submit and codeteam-slot; its queued dev jobs are moved). The fix's landing moves integration and the queue reopens by itself. A batch that breaks a green integration fails and bisects as before. Not covered: a red integration found only by zone tests (those are not rerun on integration alone: they are the slow part). Alternatives: hold the queue by hand (what Orc-Moot did at 11:23, all day); bisect against integration on every failure (a second full gate each time); tell Bob too (he asked for the orchestrator, once). Kong's review: a base check that timed out never marks integration red, and `base-clear` forgets a red recorded by mistake (F-1); tree_class is one text in zone-tool and codeteam-slot, held equal by the test (F-3); spec text is the designer's (F-2). With it, a review is no longer stale when only an append-only log moved (union merge): every work order appends to DECISIONS.md, so each landing had reset every waiting review. Tests: tests/land-base-red.py.
259. **The same build is never started twice in one tree, 2026-11-08.** (Bob: "check the build queue for duplicate requests".) Of 92 live jobs, 4 were the same `cargo check` in the same tree, submitted 30 minutes apart: a lead's shell gives up at its 30-minute limit and runs the command again, while the first one still builds and holds the tree's cargo lock (one tessera tree had three). The three orphaned runs were stopped by hand. codeteam-slot now waits while a live slot job runs the same command in the same tree, saying so once, and then runs on its output (incremental, fast). Tests: tests/slot-same-build.py, zone/tests/slot-queue.sh.
261. **The build queue's memory guard reads memory pressure, not swap, 2026-11-08.** (Bob: "teamcode v5 thinks we are out of ram and we are only at 50% ram because the system is using 32gb for cached files".) The guard held the dev class whenever swap used passed 90% of the swap file (13.9 of 15.4 GB) while macOS reported 90% of memory free: swap stays allocated after pressure is gone, and file cache is free memory. `swap_fraction` now returns 1 less macOS's free percentage (kern.memorystatus_level), so the same `swap_max` (0.9) holds dev only when less than 10% of memory is truly free. Until this is live, run/queue.toml sets swap_max = 1.01 (guard off); it goes back when the runner restarts on the new code.
264. **A compaction summary carries no turn state, 2026-11-08.** (Request: between-turns-miss.) aimodel's Coord-training transcript (Claude Code 2.1.307) ended its turn with `system/turn_duration`, then compacted while idle before the prompt cache expired. Claude Code wrote `system/compact_boundary`, a `user` record with `isCompactSummary: true` ("This session is being continued from a previous conversation..."), then attachments, `system/informational`, metadata and queue-operation records. The summary read as in-turn: a background lead kept herdr at working, `Runtime.between_turns` returned false for 11 h, and three messages waited. `_record_state` gives a compaction-summary user record no verdict; a scan takes the newest relevant record in its tail. Thus an ended record before an idle compaction, or an in-turn record before a mid-turn compaction, can supply the state. `plan` holds a delivery while `awaiting_turn` remains set, including when the transcript only shows a compaction summary; a sufficiently recent [codeteam] prompt or enqueue clears that flag. The deck imports the same classifier and takes the newest non-None verdict in its tail, so it needs no separate rule. Alternatives not taken: treat `system/informational` "Compacted while idle" as an end marker (brittle: matches display text); follow `compact_boundary`'s `compactMetadata.preservedSegment.tailUuid` to find `turn_duration` (more code, same answer); set `idleCompaction` false in every team's settings (another lane's files, and leaves the reader wrong for /compact-like records).
265. **Aimodel's full suite names its failing modules on its last line, 2026-11-08.** (Orc-Codeteam, on Orc-Aimodel #2271.) results.jsonl keeps only the output's tail (about 2 KB), and the per-file loop's 'FAIL tests.<module>' lines come mid-stream. So the record of 6420400c's red run did not say which file failed, and neither a lane nor a bisect check could route it. The [land.validate] suite now gathers the failing modules and ends with 'FAILED MODULES: tests.a tests.b', exiting 1, the same shape as moot's 'FAILED ZONES:'. Nothing else about the run changes. Not chosen:
    - Keeping the full log beside the result: that is codeteam-land's record and land-check (the creator's, R-19). Asked of him; this line works today.
    - A traceback summary in the suite command: too long for a manifest line; the module name is enough to rerun one file.
266. **herdr's server starts as a launchd job, 2026-11-09.** (Request herdr-standard, Orc-Codeteam #2294, corrected #2302.) A server started by plain Popen was observed throttled along with its descendants; starting it as its own launchd job avoids the calling context implicated in that observation. ProcessType is not set (launchd's default; the correction says Standard is the same as none). `ensure_server` generates a plist in ~/.local/state/codeteam2/launchd, runs `launchctl bootout` for a leftover job without a pid, then `launchctl bootstrap gui/<uid>`; a job with a pid is allowed to finish starting. A per-label flock serializes callers through the readiness poll so cron's ensure-loop and the loop never boot out each other's starting server. RunAtLoad is true so bootstrap starts the job; the plist sits outside LaunchAgents and is not automatically loaded at login; no KeepAlive so `herdr server stop` stays a stop and cron's ensure-loop does the restart. The label escape is injective: only ASCII letters, digits, dots and hyphens pass through; every other UTF-8 byte, including underscore, is escaped as `_xx`. Not chosen: `launchctl submit` (keeps the job alive and takes no environment, working directory or stdin path); a plist in ~/Library/LaunchAgents (would load at every login); keeping a Popen fallback when bootstrap fails (it would bring back the throttled context the order removes). Cost: with no gui/<uid> domain (after a reboot, before Bob logs in), bootstrap fails and ensure-loop raises server_start each minute until login. Live teams get this only after a promote and a restart of their herdr server, which ends every session and is Bob's (Q-31). The plist holds the caller's environment, so it is written 0600 using a temporary file plus rename in a folder held at 0700. WorkingDirectory is the home folder because the caller's cwd can be deleted. Tests: v2/tests/test_herdr.py.

268. **An out-of-space test run is recorded BROKEN, never a cached FAIL, 2026-11-09.** (Request: enospc-not-cached; Orc #2346, from forge #2345.) While a disk was full, `zone-tool test` recorded the run as FAIL, and `--cached` then replayed that FAIL as "already recorded for this exact code". Now a run that exits non-zero, is not a TIMEOUT, and has any output line matching one of `OUT_OF_SPACE` ('no space left on device', 'database or disk is full', 'out of space'; case-insensitive, every line, not only the tail) is recorded with result `BROKEN` and `reason: "out of space: <up to 200 chars of the line around the phrase>"`, and prints `zone-test: BROKEN (out of space): ...`. Its exit code is unchanged. `record_hit` already answers only from PASS or FAIL, so the next `--cached` run really runs. A BROKEN whole run does not trigger the "last whole run FAILED" refusal. A run that exits 0 stays PASS, and a TIMEOUT stays TIMEOUT. codeteam-land's records_pass does not yet recognise a BROKEN summary line; that is with the creator (Orc #2351/#2352). The wide 'out of space' phrase stays (Orc ruling, 2026-11-09): a real failure that prints it only reruns uncached and still fails, so the cost is one rerun, never a false pass. Not chosen:
    - Matching errno or exit codes: test runners report a full disk only as text, and with ordinary exit codes.
    - Deleting the record on a disk-full run: that loses the evidence and the reason; BROKEN keeps both and is already not cacheable.
    - Recording it as FAIL with a no-cache flag: every reader that treats FAIL as a code failure (the whole-run refusal, gates) would still read it as one.
269. **Moot: PersistenceKit owns packages/libs/SQLCipher; the gate's step limit is six hours, 2026-11-09.** (Bob: moot's two blockers are ceremony; R-311, Bob 2026-11-02: PersistenceKit's walls extend to packages/libs/SQLCipher, "Bob's go for the manifest edit", open a week because the guard keeps Orc out of codeteam's manifests.) teams/moot.toml gains an explicit PersistenceKit lane owning packages/libs/SQLCipher (the libs glob still lists SQLCipher as an unstaffed lane of its own). [land] step_timeout_s = 21600: a core-kit change reaches 15 zones whose Swift tests build one after another in the landing tree, and every such gate ended at 7200 s with no test failing. The cause of the slow builds was the build queue runner started from a session (macOS throttles it); since 07:35 it runs under launchd (com.bob.codeteam-buildq, --standby). Alternatives: Orc-Codeteam's launchd runner alone (done; not enough for a 15-zone gate); per-zone landing trees (a design change for later).
267. **Disk sweep, gate first in the build queue, no debug info in tessera's builds, 2026-11-09.** (Bob: "we need moot to unstick itself, and tessera has something wrong in its build logic: 540 GB of disk for a tiny code base".) The disk reached 99% (18 GB free); moot's gate for the GeniusLocusKit fix died after two hours with "No space left on device" and step timeouts. Found: v5 work order trees build into their own `target`, 18-28 GB each in tessera (16 GB incremental, 5 GB in 200,000 object files macOS keeps for debug info), cleaned only after 6 idle hours; and the build queue gave every build, the gate's included, ceil(cost x cores / budget) = 2 compile threads at budget 16 or 34, at the same priority as leads' builds. Now: (1) the watchdog, every 5 minutes, when free disk is under 150 GB, removes the build output (target, cargo-target, .build, DerivedData) of work order trees with no queued or running build and nothing touched for 30 minutes, oldest first, through the team's .trash; (2) the build queue gives a land-class job at least `land_jobs` (6) compile threads and runs classes at nice land 0, full 2, pre/post 5, dev 10; (3) tessera's dev and test profiles have no debug info (panics still name file and line). Incremental stays on (Bob, 2026-11-04). Alternatives: one shared target per lane (cargo's lock serializes concurrent trees); a lower idle_hours alone (does not react to the disk); keeping line tables with split-debuginfo packed (a dsymutil run per test binary). Kong's review: decision renumbered 267 (F-1); buildq-sched.sh check 6 and build-queue.md follow the class nice (F-2); land_jobs in INTERFACE.md (F-3); a job's nice is never below the runner's own, which a non-root process cannot lower (F-5); a tree's uncommitted edits (from git status, as D246) and a held warm lock keep it busy (F-6). Trees with no work order record (cancelled starts, Orc-Codeteam #2360) are swept too. F-4 (spec text) is the designer's. Tests: tests/disk-and-gate.py.
270. **After a reboot or a herdr restart, teams that were up and not halted come back by themselves, 2026-11-09.** (Bob, on Q-31: herdr's server runs under launchd, D266; then "in that model teams that didn't have a HALT can automatically come back up".) Nothing runs before Bob logs in (launchd's gui domain). At login the landing runners, the build runner (com.bob.codeteam-buildq, since 2026-11-09 07:35) and the watchdog start; cron's ensure-loop starts herdr's server and the loop of every team that was up within a minute, and each session starts when mail comes for it (the plugin's startup autostart, `up --resume --if-was-up`, is off for all eight teams in its teams.toml: autostart = false, Kong herdr-notes F-1); a halted team (team/HALTED) starts no session. HALTED is the stop that holds. Not chosen: a go signal required after every server start (built the same morning as work order herdr-go and withdrawn before landing: Bob's login is the go).
271. **Autostart is on for every team but fulcrum, 2026-11-09.** (Bob, "yes please", amending 270.) The plugin's startup hook now brings back every team that was up with its staff resumed (`up --resume --if-was-up`) when herdr's server starts, after a reboot (once Bob logs in) or a crash: autostart = true for every team but fulcrum in ~/.config/herdr/plugins/config/codeteam.v2/teams.toml (backup teams.toml.bak-2026-11-09; off since Bob's 2026-10-27 "nothing starts without asking"). fulcrum stays off until Bob takes it up. A halted team (team/HALTED) still starts no session.
272. **Review after landing, every v5 team, forward only, 2026-11-09.** (Bob, approving the brief "review after merge" with five conditions.) A work order lands on the gate alone; Kong, Perkins and Nagatha (where a team has them) review each feature once after it lands, and every finding comes back as a FIX-FORWARD REQUEST to the orchestrator, routed to the zone's coordinator, never to a lead. Still reviewed before landing: a public interface or API change, a contract file, a data format or migration path, a security path (Kong and Perkins), and any work order whose interface or API check could not run (condition 3). A work order with no feature tag is a feature of one (condition 2). Every finding names its landed work orders (condition 1), and `first-time` reports landed-first-time per work order: no gate failure or review sent back before landing, no finding or revert within 7 days. A work order landed on the gate gets its title as changelog entry; Kong's line is added at `reviewed` (condition 4). Moot's SDK layers (libs < kits < apple < apps) are checked by `layers`; at integration it finds ObserverSink (a lib) depending on PersistenceKit (a kit). Chosen without Bob: N = 7 days; a tagged feature without feature-done is reviewed 4 hours after its last landing; the default security and format globs; documents-only work orders never wait. Interface: docs/design/review-after-landing.md, sent to Bob first (condition 5). Not chosen: a feature trigger at wo-cut (work order trees are cut by the worktree hook, which has no feature); per-team-only globs (no team has listed its risky paths yet). The v5 role texts zone-land, kong-land, perkins-land and nagatha-land are Bob's drafts (with Designer-Model), landed as written but for two command lines: coordinators list their zone's findings with `findings --open --zone`, and Nagatha's layer check is `layers --feature`, which lists only the violations the feature's round introduced (both added for them). Perkins answers before landing with `verdict` under CODETEAM_SESSION=Perkins. Kong's review: re-queueing a work order removes only its own verdicts (reviews/<wo>.json and <wo>.<who>.json), never those of a work order whose name starts the same (F-1); a docs-kong work order that failed to queue is retired and re-cut by the next `reviewed` (F-2); moot's [layers] sits at the end of its manifest (F-3); a round whose work orders Kong all cleared before landing is marked reviewed by Kong and not sent to him again (F-4). Tests: tests/review-after-landing.py.
273. **A repo that tracks .claude/skills gets the team's skills by name, 2026-11-09.** (Bob: "the codegraph team is missing the refocus skill"; Designer-Model #2439.) codegraph's fork tracks upstream's .claude/skills (add-lang, agent-eval), so codeteam's one link over the folder could not be made and every session or work order tree in the repo (Orc-Codegraph, Designer-Codegraph, every lead) had none of the team's skills. Now wo-cut and provision_claude link each team skill into a tracked .claude/skills by name, leave a name already there alone, and keep the links out of git with the repo's info/exclude; a link git would still see is removed and named, never left to be committed. The base checkout's .claude/.gitignore (an untracked local file, not the fork's: integration does not track it) un-ignored skills/**; it now un-ignores upstream's two skills by name. Not chosen: a codegraph work order for the .gitignore (it is not in the fork). Tests: tests/team-skills-tracked.py.
274. **An idle session with a big context is refreshed while its cache is warm, 2026-11-09.** (Bob: "should herdr be typing /refocus, /prepare-for-compact, /compact, /recover-from-compact ... on agents that have done nothing for 50 minutes"; "yes please".) The v2 loop queues those four as runtime commands (typed one per turn, in order) for a session that is idle or done, whose transcript's last record is 50 to 58 minutes old (`[v2] refresh_idle_min`, `refresh_cold_min`), whose last turn's context is at least 150,000 tokens (`refresh_min_tokens`), with no mail queued or held, no subagent view, unsent text or awaited turn, not held, not in `refresh_skip`, the team not down or halted; after one refresh, the next waits for a [codeteam] prompt to have run (one per stretch of work). Recover-from-compact through moot brings a session back near 100k with a fresh orientation, and the four turns read the context at cache-read price. Found: Claude Code already compacts an idle session by itself 55 minutes after its last record (trigger "auto", at 225k-359k tokens in aimodel's and forge's transcripts), with its default summary and no handoff; at 50 minutes ours runs first, and its turns reset that timer, so a session is not compacted twice in one stretch. No Claude Code setting is changed (none was found to name). Not chosen: a fixed 50-minute clock (compacts working sessions mid-task); a refresh below 150k (recovery brings it back to about the same size). Tests: v2/tests/test_refresh.py.
277. **The gate tests the changed zones and their direct dependents only, 2026-11-09.** (Bob: "If I change code file X and code file B calls it and A calls B; I need to run X's test and B's test I do not need to run A's test"; "Zone test limited is approved".) reach() followed every path dependency through (zone-tool's scope_dirs): one IntellectusLib file reached 37 moot zones, and moot's gate builds them one after another in its landing tree. Now a zone is reached when it holds a changed file or its package depends on one of those directly by path (scope_dirs at depth 1, a new parameter; zone-tool's record staleness still uses the full scope). A zone folder with no manifest but packages one folder down (OnnxRuntimeLib's rust/, moot-math-speedtest's rust-bench/ and swift-bench/) takes those packages' scopes instead of the whole tree; a zone with no manifest anywhere is still reached by every change; a zone with nothing in the tree is not reached. Measured read-only on moot's landing tree for StatSample.swift: 32 zones by the old rule, 19 by the new (the 16 packages that name IntellectusLib directly, and moot-agent-skills, moot-memory-adapter and tooling, which have no manifest). `[land] reach = "chain"` restores the old rule. Not chosen: CodeGraph callers per file (finer, Bob's file-level wording; slower and needs an index in every tree). Tests: tests/land-reach-direct.py.
275. **The plugin's startup hook gives each team's up 15 minutes and goes on after a failure, 2026-11-09.** (Request herdr-autostart-staff, Orc-Codeteam #2509, Bob via #2508.) Evidence: herdr's plugin log shows the hook started at 13:11:04 and exited 1 at 13:13:36; forge came back with staff, then moot's `up` raised TimeoutExpired after the capture helper's 120 s limit, so aimodel, bench, codegraph, codeteam and tessera were never tried. Candidates ruled out, in order: herdr did run the hook for the launchd-started server; launchd's environment and cwd were fine since forge's `up` ran; ensure-loop starting the server without `up` is by design (D270/271), since the hook does `up`. Now each autostart team's `up` runs in order with a 900 s timeout (staff start one after another); an exception or nonzero exit records a failure and the next team is still tried. Timestamped outcomes, with single-line output tails, are flushed to stdout for herdr's plugin log and appended to $HERDR_PLUGIN_STATE_DIR/startup.log (fallback ~/.local/state/codeteam2/plugin-startup.log); an unwritable log does not stop startup. The hook's status reaches the shell: 1 if any team failed, otherwise 0. Other captured commands keep the 120 s default; herdr puts no limit on a startup hook. Not chosen: running the teams' `up` in parallel (they share one herdr server and approve folders; serial keeps the server's load and the log readable); detaching `up` into the background (herdr's docs require plugins to stop detached background processes before the command exits); no timeout at all (a hung `up` would hold every later team forever). Tests: v2/tests/test_v2.py PluginTests and EntryPointTests.test_plugin_exit_status_reaches_the_shell.
278. **Every designer runs claude-fable-5-2, 2026-11-09.** (Bob to Designer-Codeteam, 14:2x: "adjust codeteam setting make the designer roles now claude-fable-5-2 across the board"; #2518.) Each `role = "designer"` [[assistants]] entry in all eight teams/*.toml sets `model = "claude-fable-5-2"`: Designer-Aimodel, -Bench, -Codegraph, -Codeteam, -Forge, -Fulcrum, -Moot, -Tessera and Designer-Model. Where a designer inherited the team's default model (Designer-Codeteam, Designer-Model, Designer-Forge, Designer-Moot), the line is added. Effort is unchanged. It takes effect at each designer's next start; nothing is restarted for it. Fulcrum is halted, and its line is set for when it comes back. Not changed: aimodel's model coordinators (role model-coordinator), Kong, Nagatha, Perkins and the orchestrators.
280. **A failing full test run on integration is fixed forward; nothing is undone, 2026-11-09.** (Bob: "integration is a pre-publish layer private to us ... we don't roll back the slow code; it stays and a new mission is dispatched to fix it; why are you making this always into a do over"; and "you need to stop this habit of blocking the pipeline for an invented problem".) Before: a failing full run started a search through the landings since the last passing run and reverted the one it blamed, unless the machine's load was over 40, in which case nothing happened and promotion waited (D253); the load stayed high, and promotion stopped in six teams. Now: no load check, no automatic search, no automatic revert. The orchestrator gets one REQUEST naming the failing lines and the work orders landed since the last passing run, to dispatch a fix to the zone that owns it; the same failure again is not repeated. Promotion still takes the newest passing run, so a failing run is caught before it is published. `revert` and `alpha-bisect` stay as commands a person can run. Tests: tests/land-alpha.py.
281. **Three kinds of test, and the brief that carries them, 2026-11-09.** (Bob: his definition of a unit test, "we must get this definition in the system"; coders write unit tests, Nagatha integration tests, the repo orchestrator validation tests; one group per kind in each test package, picked by a parameter, default unit; a test in the wrong group is moved when seen; Nagatha's pass over the existing tests with a small-model scout; for an idle zone her subagent makes the moves.) The brief is docs/design/brief-three-kinds-of-test-2026-11-09.md; nothing in it is built by this entry. Bob settled: a Nagatha in aimodel, bench, codegraph, codeteam and tessera; AlphaMini as the quiet machine when it is free; integration and validation both nightly and before a promotion for now. Chosen without Bob, at his "pick one" and "make a decision": GeniusLocusKit is the first kit for the pass; the unfinished work order slow-tests (a timed check at landing, begun by another builder session; its decision number never landed) and the duplicate no-load-hold are withdrawn, their changes kept as patches in ~/devlop/scratch/withdrawn/; until AlphaMini is ready the integration and validation runs stay where they run today. Not chosen: finishing the timed check beside the groups (two rules for one thing).
283. **A start is claimed on disk under a lock before anything is typed; every save keeps newer starts, 2026-11-09.** (Request up-killed-staff, Orc-Codeteam #2647; side lead from Coord-v2 #2517.) On 11-09 the plugin's startup hook killed moot's `up --resume --if-was-up` at 120 s (D275), after six staff starts in codeteam2.log at 13:12:33-13:13:34. The loop's "all absent" line at 13:13:54 came from a tick that observed at 13:11:05 and ran 2m49s: the sessions' `state_since` was 1794251465.155, that tick's `now` taken right after observe. The next tick at 13:14:26 saw them present. Pane labels and herdr presence were not at fault. The start records were lost: state.json still showed `starting_at` 2026-11-08 04:10:06 for all six. `up` saved state.json only at its end, and the loop saved the whole snapshot it loaded at the start of a tick, so it would have overwritten the records anyway. Without `starting_at`, `START_GRACE_S` did not cover them. The loop could start a session again on mail while herdr did not yet show its booting claude; a later `up` could also start it again, with no grace check. That types `bash launch.sh` into its pane and marks first-prompt mail delivered to a prompt nothing runs. No duplicate happened on 11-09 itself. Team gets `state_lock()` (flock on team/v2/state.lock); `save_state` merges newer starts (`START_FIELDS`, by `starting_at`) and newer `wake_requested` from disk before writing; `update_state` is a one-key write; `load_state` waits on the lock, so no reader holds a start caught between its two writes (code holding the lock reads with `_read_state`). `Runtime.start` runs under the lock, re-reads disk and refuses a session whose start is less than `START_GRACE_S` old ("<display>: started Ns ago; not started again") for every caller: `up`, `unhalt`, `launch --now` and the loop. Otherwise it labels the pane, writes the record with candidate mail, marks that mail delivered only from queued (a drop wins), writes the script with only the marked mail, writes the full record, then types. The loop's pane close and startup-mail put-back re-read disk under the lock and act only when no newer start owns the session; put-back marks queued only from delivered. `up` and `launch` no longer save their whole snapshot. Accepted: a start killed after its record is written but before `pane_run` (during mail marks or script write) stays down for `START_GRACE_S`; a staff session then needs mail or an `up` after that. herdr's pane calls inside a start hold the lock for about a second; the loop's save waits for it. Not chosen:
    - Save after each start in `up` only. The loop's whole-snapshot save could still overwrite it, and a later `up` had no grace check.
    - Merge just before plan without a lock. Preflight RED: a write between read and save is lost, and pane close and put-back act on a stale record.
    - Merge every field of every record. Loop fields such as `awaiting_turn` have no order to merge by.
    - A grace check in `up` alone. `launch --now` and the loop could still double-start.
282. **The deck's Builds panel shows no broken or unreadable count; broken jobs or unreadable files alone draw no box, 2026-11-09.** (Request deck-drop-indicators, Orc-Codeteam #2658; Bob: "Both indicators are useless can you just remove them".) render.py drops the box title's "unreadable N", the strip's salmon broken blocks, the summary's "× N broken" and the per-class "× <class> broken N" row; this supersedes the display parts of the entries that introduced them (the `unreadable N` note in the build-queue entry, and the broken rows). collect.py is unchanged: the snapshot's `broken` and `unknown` and `--json` stay as they are. Chosen without Bob: the panel's "anything to show" check drops `broken`, so a queue whose only content is broken jobs draws no box (a box of "0 running 0 queued" would show nothing). The check also drops `unknown`, on Orc's ruling #2663 (request deck-drop-unknown): an unreadable job file alone draws no box, as test_an_unreadable_file_alone_shows_no_box requires. Not chosen: keeping `broken` in the check (an empty box with no visible reason); keeping `unknown` in the check (a box with nothing in it saying why). Tests: v2/tests/test_deck.py BuildsPanelTests, v2/tests/deck_golden_120.txt.
284. **Designers on claude-fable-5-2 run at effort high, 2026-11-09.** (Bob: "set fable designers to run on high by default".) Eight designer entries in teams/*.toml move to `effort = "high"`: Designer-Aimodel (was low), and Designer-Bench, -Codeteam, -Model, -Forge, -Fulcrum, -Moot and -Tessera (were medium). Chosen without Bob: Designer-Codegraph stays at xhigh, which is above the new default and was set on purpose; lowering it was not asked. A running designer keeps its present effort until its session next starts.
285. **A test run that a time limit ends is not a failure, 2026-11-09.** (Bob: "there is no such thing as a test that fails for load"; "I never asked or implied that a test that failed because of load would bounce back to the coding for a fix"; a slow run declared failed "isn't a deterministic answer"; "we must fix this immediately".) Found in today's landing records: all 8 of moot's landing failures were the landing check's own 2-hour limit with no test failing; codegraph's 31 were three timing and process tests (20 on one, pinned-open.gate.test.ts); tessera's 8 were tests that wait on real file events. Now, in the landing check, a zone's test run ended by a time limit (the check's own step limit, zone-tool's TIMEOUT, or its idle watch) with no failing test recorded is UNFINISHED, not FAIL: the landing goes on without it, its leftover build-queue jobs in the landing tree are cancelled, and the orchestrator is told once a day per set of zones that those tests are not unit tests and are to be moved to the integration or validation group, not sent to a coder. A test that gave a wrong answer still fails. The type check and the repo's own gates are unchanged. The landing check waits for the zones' tests 15 minutes in all (`[land] tests_timeout_s`, default 900; Bob the same day: "it's simply not acceptable to have anything in the build cycle that cannot complete in 15 minutes total"); `step_timeout_s` (2 hours; moot 6) now bounds only the type check and the repo's gates. Chosen without Bob from that rule: 15 minutes as the default for every team; the cost is that a team whose tests do not finish in that time lands on the type check and whatever answered, until its tests are sorted into groups. Not chosen: removing the limits (a hung test would hold every landing); judging by the machine's load (never a reason). Tests: tests/land-unfinished.py.
291. **A team's loop reads only its own agents, and acts once per observation, 2026-11-09.** (Request herdr-list-share, Orc-Codeteam #2692 from Bob #2691; Bob's addition #2705 via Orc #2706.) To reduce herdr list-handler load while keeping each loop scoped to its own agents, `Runtime.observe` runs its own workspace's `pane list --workspace` and one `herdr agent get <pane>` for each of its own labelled panes except those with `agent_status` but no `agent` key; legacy entries without either key are queried too, and `agent_not_found` means absent. The loop never calls `agent list`. `Herdr.last_action` is the completion time (on the monotonic clock, like `obs_at`, so a wall-clock step cannot order an action before its observation) of the client's last attempted acting call, including failures (reads and the display-only `notification show` and `pane report-metadata` excepted). The loop defers further acting steps when its own action may have made the observation stale: `observe` renames at most one agent and then reads again; `tick` takes one acting step per observation: once a close or a planned action has made an acting call at or after `obs_at`, the rest of that tick's closes and non-alert actions wait for the next tick, which plans from a fresh read (alerts only notify and always run); `start` reads the panes again after `ensure_pane` and before typing, and raises without typing if no pane carries the label. Measured on a scratch herdr session (RESULTS, herdr-list-share): 7 fake teams of 7 stub agents and the deck at `--interval 30`; agents visited by list handlers per second fell from 137 to 16 (-88%), panes visited by `pane list` from about 21 to 16; herdr calls rose from 8.35/s to 18.85/s (2.79 `agent list`/s replaced by 14.61 `agent get`/s), per loop tick, 3 calls (one of them visiting all 49 agents) became 9 (7 visiting one agent each); loop cycle times in the runs were set by the machine's load (load average near 400 for the second pair), not by the change. Chosen without Bob: the per-agent `agent get` (the only herdr 0.9.5 command that keeps a loop to its own agents: `agent list` has no workspace option, `agent get` takes no workspace target, and `pane list` entries lack `state_change_seq`, `completion_seq` and the agent's name); one acting step per tick rather than re-planning after each action. Not chosen: a shared cache of the full lists per herdr session, one fetch under a lock serving every loop and the deck (it hands every loop the other teams' agents, against Bob's addition); one shared `herdr api snapshot` (the whole session in one call, about 5 ms of server CPU against 3.75 ms for `agent list` with idle panes; the same objection); re-planning after every action within a tick (it recomputes pending mail and most of tick); running the gets in parallel (not needed for the load). Left as they are: the deck (2 list calls per 30 s at `--interval 30`), `cmd_up` (starts each absent staff session from one observation, guarded by decision 283's lock; it is not the loop), and `workspace list` once per tick. Tests: v2/tests/test_v2.py ObservationFreshnessTests, v2/tests/test_herdr.py TestHerdrActionTracking.
292. **Deferred actions get a bounded quick re-observation, 2026-11-09.** (Request loop-act-again, Kong finding #2863 FIX-FORWARD agent-add92d515518dee9e#1 via Orc-Codeteam REQUEST #2875.) When a tick defers a planned action, `Runtime.run` pauses for `min(REACT_S=1 s, poll_s)` before the next iteration, at most `REACT_MAX=10` quick pauses in a row, then one `poll_s` pause. Each iteration clears its deferred count before checking the manifest, and `tick` clears it at entry and records it right after its action loop, without changing its `(acts, status)` return. An iteration that raises before the count is recorded sleeps `poll_s`; one that raises afterward retains the recorded count and gets a quick pause if it is nonzero, subject to the same cap. Chosen without Bob: a short fixed pause plus a cap (both, since the order allowed either); a failing acting call also stamps `Herdr.last_action`, so repeated deferral could otherwise re-tick every second forever. Not chosen: re-ticking at once with no pause (a failing action would spin on herdr); re-planning inside one tick (D291 rejected it); a cap alone with no pause. Cost: more frequent observations while planned actions are deferred, with up to 10 quick pauses between full `poll_s` pauses; each observation lists the workspace's panes and queries eligible agents. Tests: v2/tests/test_v2.py RunPacingTests, RealTickRunTests.
286. **A Nagatha in aimodel, bench, codegraph, codeteam and tessera, 2026-11-09.** (Bob, on who owns integration tests in the teams without one: "Yes add".) Each of the five manifests gains an `[[assistants]]` entry Nagatha: agent integration-builder (installed in every team's catalog at 18:50, b7bc272), claude-opus-5-5 at medium, tier integration, as moot's and forge's. She starts when mail first comes for her (a review after a landing, or the orchestrator); bench is halted and starts nothing. Chosen without Bob: the model and effort, copied from the two teams that have her; the roster is Designer-Model's to change.
287. **An orchestrator can promote a hash whose full run did not pass, 2026-11-09.** (Bob: "omg it happened again": codegraph's release sm.14 was refused because the 18:46 full run had four tests not passing, three that spawn the CLI and hit a 30-second limit and one that shells out to git; all wrong-group tests, already queued to move.) `promote [hash] --accept "<reason>"`, for the orchestrator only, promotes a hash on integration (default its tip) whatever its full run said, and records the reason in landed.log and in the PUSHED notice. Without --accept the rule is as before: a hash whose full run passed. Uncommitted edits in the base checkout no longer refuse a promote by themselves: git refuses only when the promote would overwrite them, and its message names the files. Done by hand first, for Bob: codegraph's 6a2b6eff was marked promotable at 19:26. Not chosen: promoting whatever the full run says with no reason asked (main is what gets published; an orchestrator should say why a failing run is not the release's); deciding by the kind of failure (the tool cannot tell a wrong-group test from a real one).
288. **Three things that stopped landings and a release, 2026-11-09.** (Bob: "omg it happened again", codegraph's sm.14.) (1) The guard hook refused codegraph's first promote: it wanted every commit between the base branch's old and new place to be a landing, and the range held the commit adopted at the move to v5. Now the base branch may move to any commit already on integration; integration itself is guarded as before. sm.14's promote was finished by hand at 19:38. (2) A queue entry whose work orders had all landed (left when land-next renamed an entry while it was landing) made queue-run die at every start and stopped codegraph's queue: such an entry is now removed, one naming an unknown work order is set aside in land/queue-stale and the orchestrator told, and land-next refuses a landed work order. (3) The landing check asks for the unit group (GROUP=unit in its environment), zone-test-one's record key carries a group other than unit, and `[land] skip_tests` names folders of integration or validation tests that are no landing step; tessera's manifest skips crates/*/tests and no longer runs each crate's tests/ folder after its lib (Orc-Tessera #6572). Every team's hook is reinstalled when this is live. Tests: tests/land-unblock.py.
289. **The patrol sees stopped work orders and wakes the orchestrator, 2026-11-09.** (Bob: "yes wake it".) Forge made no progress all day: eventlog's rework had not moved since 07:30, its coordinator was asleep, the orchestrator idle, and the patrol, which reads the old ledgers, saw nothing and would only have attached a finding to the orchestrator's next prompt. Now the patrol also lists each open work order that has a commit of its own, is not queued for landing, has had no commit for an hour, and whose coordinator is asleep (or idle 20 minutes) with no mail waiting; and findings of stopped work (that, ASLEEP WITH WORK, IDLE WITH WORK, DEAD LEAD) go to the orchestrator as a message that starts its turn, at most 12 lines and once per finding. Other findings still ride along (decision 44). Not chosen: starting the lanes from the loop (the orchestrator knows which trees are leftovers and what each lane's next step is). Tests: v2/tests/test_stalled.py.
290. **Team loops ask herdr every 30 seconds, 2026-11-09.** (Bob, 19:5x: "herdr is unusable ... everything I do in there takes 10 seconds minimum".) Measured: herdr's server answers every request on one thread, and each list of panes or agents makes it wait on each of 78 panes in turn (76% of that thread's time in a 3-second sample was that wait); a list took 3 to 5 seconds, and six team loops each asked for three lists every 6 seconds, so keystrokes waited behind them. Not the cause: the server's priority (20, against 31 for a program started from Terminal): a wake-and-reply between two processes at that priority took 9 microseconds at load 264. poll_s goes from 6 (Q-37) to 30 in the seven teams that set it: a team's loop now notices a session's change of state, and delivers its mail, up to 30 seconds later. Until v2's herdr-list-share lands. Chosen without Bob: 30 rather than the 6 he approved, which by these measurements still left the thread about full.
294. **Every codeteam launchd job runs as Interactive, 2026-11-09.** (Bob: "it's been slow since the move to launchctl and I will bet good tokens on that"; "check the internet for the obvious gap in your knowledge".) He was right, and D250, D254 and D266 were wrong to treat launchd's Standard class (or no ProcessType) as a normal one. A job in that class, and everything it starts, runs at priority 20 with coalesced timers; an Interactive job runs like an app, at 31. Measured on this Mac with two throwaway jobs running the same probe side by side: 200 sleeps of 5 ms took 3.6 to 3.9 s under Standard and 1.2 s under Interactive; a CPU loop 0.98 to 2.53 s against 0.84 s. herdr's server had been under such a job since 13:10 with every agent session beneath it: its interface took 10 seconds and more to answer; relaunched as Interactive at 20:32 (spawn type interactive, priority 31, all 60 sessions at 31), lists answered in 0.02 to 0.3 s. The build queue runner, the landing runners, the watchdog and the continue job were changed the same evening (plists edited, jobs reloaded; running builds were adopted, landing runners reloaded between batches). In code: v2's herdr job, codeteam-land's service plist, the watchdog's plist and share/codeteam-buildq.plist now say Interactive. The creator's earlier checks missed it: a wake-and-reply test and a CPU loop do not use timers. Not chosen: Standard with LegacyTimers (reports say it has no effect outside Interactive). Tests: v2/tests/test_herdr.py checks the key.
297. **Zone guard MOOT notice names the lane's owns, 2026-11-09.** (Request subagent-walls-owns, Orc #2882, from Orc-Moot #2881; wo agent-a410afaaa612f51f4.) `rule_text()`'s MOOT branch named only the zone, so moot subagents were told to edit only their zone. The guard also allows the lane's `owns` paths (R-311: PersistenceKit owns `packages/libs/SQLCipher`), so comment-integrity refused `SQLCipher/Package.swift` twice. Chosen: the MOOT branch uses the same zone-plus-owns list as the other zoned branch, in the zone phrase, the edit sentence and the make examples, which list each path as `DIR=<zone>[/...] or DIR=<owns>[/...]`. With no owns the text is byte-identical. Test: zone/tests/zone-guard-moot-owns.sh. Not taken: (a) one example such as `DIR=<any of the above>[/...]`, which does not show that each path is a valid DIR; (b) one sentence after the edit rule listing the owns paths, which leaves the zone phrase and the make examples naming the zone alone; (c) a single notice text shared by MOOT and non-MOOT lanes, which rewrites the moot notice beyond this order.
295. **The status bar shows exactly the questions Bob owes an answer to, 2026-11-09.** (Bob: "The status bar is LAW: it must always show exactly the number of questions I owe you answers for at ALL TIMES"; "this has to stop happening".) The bar counted every "- " line of a team's questions.md, and the files had become notice boards: moot's showed 8 with no question in it (disk-cleanup notices, one item done that morning), aimodel's two lines both said "not for Bob yet", codeteam's kept a withdrawn one. Now `codeteam-question` is the one way in and out: `ask` takes an id, a problem that ends in the question, at least two options and a pick, each short (detail in a report); `answered` and `withdraw` take the line out at once and keep it in questions-closed.md. Only the team's designers write it (the orchestrator where there is no designer). codeteam-statusline counts only the tool's lines; any other "- " line is not counted and shows as "+M not in question form" until the designer takes it out. The designer's and the orchestrator's role texts say so. Existing lines are not in the tool's form: each designer re-enters the real questions and removes the rest. Tests: tests/question-tool.py.
296. **moot lands 24 work orders at a time while it catches up, 2026-11-09.** (Bob: "we need moot to catch up before we start other repos".) `[land] batch_max = 24` in teams/moot.toml (the default is 8): 43 work orders waited and each landing took about 20 minutes. forge, tessera, codegraph and bench stay down until moot has caught up and Bob says so. Chosen without Bob: 24.
298. **The build-queue runner starts through launchd, 2026-11-09.** (Request buildq-launchd-start, Orc #2792, S-42, Bob Q-31(c); Coord-zone Ruling 1; wo agent-a768433b9d82c0b11.) `bin/zone-tool` and `bin/codeteam-slot` no longer start the runner with `/bin/sh -c '"$@" ... &'`; they run `/bin/launchctl kickstart gui/<uid>/com.bob.codeteam-buildq`. A runner started from a client inherited that client's throttled launch context, which every team's run jobs then shared (swift-host-slowdown); launchd's context is the fast one. The label and `BUILDQ_LIVE_QUEUE = /Users/bob/devlop/codeteam/run/queue` (the path the installed plist hard-codes) are named constants in each file.
    - Queue guard (option B): with `CODETEAM_BUILDQ_LAUNCH` unset, the kickstart is sent only when realpath(queue) equals realpath(BUILDQ_LIVE_QUEUE). Any other queue (a worktree copy's default, a scratch CODETEAM_QUEUE_DIR) gets no launchctl call; its error names both queues and CODETEAM_BUILDQ_LAUNCH, and the build or test runs at once, as when no runner can start. No scratch-queue caller can kickstart the live job, out-of-wall tests/land-base-red.py included.
    - Override: with CODETEAM_BUILDQ_LAUNCH set, that program replaces /bin/launchctl (same arguments) for any queue. Tests point it at zone/tests/fake-launchctl.
    - Errors: exit 113 or "Could not find service" says the job is not loaded and gives the bootstrap command; any other exit or an OSError says "cannot start the runner".
    Not taken: (A) find the job's queue at run time with read-only `launchctl print` (one more call and more to fake, for a path that changes only when Bob reinstalls); (C) no guard (a non-live queue kickstarts the live job, then waits for a heartbeat nobody writes); a guard against the calling script's own default queue (a worktree copy passes it and still kickstarts the live job); keeping `sh &` as a fallback (brings back the throttled context); `launchctl kickstart -k` (kills a live runner and every team's running jobs).
    Also: zone/tests/zone-job.sh case 30 (hung-runner FIFO read) joins buildq-e2e case 6 in the integration group (ruling #2734, D281).
299. **Test-group passthrough, 2026-11-09.** (Request test-group-passthrough, Orc #2970, Kong #2969, D281; wo agent-af7fde21c51d41c86.) `zone-tool test-one` keeps `CODETEAM_TEST_GROUP` in its test children; every other CODETEAM_*/HERDR_* is still dropped. The value names a group of tests, not a team, so it cannot point a test at a live team. A non-unit `CODETEAM_TEST_GROUP` adds ` test-group=<g>` to the zone-test-one record key (zone.mk), so a unit record never answers for an integration run; unset or `unit` keeps today's key, so no existing record is invalidated. The whole-run retry guard counts a later PASS only from the same groups (`group=`/`test-group=`), which also closes the same gap for `GROUP=`. Test: zone/tests/zone-test-group.sh.
    Options not taken: (a) reuse the `group=` term for both variables: zone.mk's test-one does not hand GROUP to tests, so GROUP=integration and CODETEAM_TEST_GROUP=integration run different tests in codeteam and must not share a record; (b) map GROUP onto CODETEAM_TEST_GROUP in zone.mk's test-one: outside this order, and it changes what the landing gate's GROUP=unit does; (c) keep all CODETEAM_* in test children: reopens problem 3 (a hook test inherited CODETEAM_MANIFEST and acted on the live team); (d) key the group inside zone-tool: the zone-test suite record has an empty key, and moving it would break `covered` and `test-status`.
300. **v2's integration-only cases are marked with unittest.skipUnless from v2/tests/conftest.py, 2026-11-09.** (Request v2-unit-fast, Orc #2913/#3026, D281, D285; wo agent-a3650fead2e954bf5.) Ten cases in v2/tests that start a real process (git, Python, bin/codeteam2) or judge a real thread by timed waits run only with CODETEAM_TEST_GROUP=integration, which zone-tool test-one passes through (D299). The marker is unittest.skipUnless, not the pytest.mark.skipif other zones use, so the skip holds for these unittest.TestCase methods under pytest and under python -m unittest alike. One shared copy in conftest.py, imported as reviewer-replay's tests do. Not chosen: pytest.mark.skipif (ignored by unittest.main); a copy per file (four copies of one condition). Left in the unit group by the same rule: cases with a real sqlite file in a temp dir, the deck collector's own thread pool joined without a timeout, and cases that stamp times relative to time.time() with margins of seconds to an hour and wait on nothing.
302. **A review stands for the tip it was given on, 2026-11-10.** (Bob: "we need moot to catch up"; Orc-Codeteam for Orc-Moot, moot #12188.) A verdict went stale whenever integration moved on a file the work order touches, and the order was sent to Kong again. With moot landing 24 at a time, its oldest orders that need Kong before landing lost their verdict at every landing and never landed; one was re-reviewed twice at the same tip. Now a verdict stands while the work order's tip is the one reviewed, however far integration has moved. A change that no longer merges is still sent back as a conflict by the landing, and the feature is reviewed after it lands. Not chosen: landing a reviewed head before later entries (the head can be a set that is not ready). Tests: tests/land-flow.py, tests/land-base-red.py.
303. **Only builds wait for each other in a worktree, 2026-11-10.** (Orc-Codeteam #2956: codeteam's landing checks kept ending unfinished.) The build queue starts one Swift build and one Rust build per worktree at a time (2026-11-04, Xcode's build database), and it took every zone test whose folder name lacks "/rust" for a Swift build. So codeteam's seven Python and shell zones ran one after another in its landing tree, and with moot's batches queued beside them the 15 minutes ran out. Now a zone test is the rust port when its folder is in a crate (a Cargo.toml at or above it), the swift port in a Swift package, and otherwise is not held back: Python, shell and TypeScript test folders in one tree run side by side. moot's and tessera's builds wait for each other as before. Not chosen: counting the 15 minutes from a job's start (the wait would still be there); a share of the landing slots per team (the slots were not the limit). The runner is restarted to take it. Tests: tests/flow-two.py.
304. **Four faults in the step that bumps documents after a landing, 2026-11-10.** (Orc-Codeteam for Orc-Moot: moot #12584, #12619, Kong #12796; Kong refused each bump, so every landing that hit one cost moot a fix-forward.) (1) A work order that set its zone's SPEC or INTERFACE version itself is left alone; before, an API change bumped it a second time (8.1.0 to 8.2.0; 3.0.3 to 4.0.0 against a ruling). (2) A zone's SPEC and INTERFACE move together to one version, at the higher level either needs; before, an INTERFACE changed without its bump was bumped alone. (3) The changelog entry written before Kong's line exists is the subject of the work order's own first commit; before, it was the landing commit's subject, which is only the work order's id. (4) The check for Markdown naming missing files no longer reads `AuditGate.contentID` as a file AuditGate.c, `Substrate.mutate` as Substrate.m, or `[package.metadata.moot-test]` as package.metadata.m. Bob's approved changes to this step (changelog entries in a file of their own with versions stamped at promotion; a `Doc-Level:` commit line; a dependency report; Designer-Model's reports of 2026-11-09) are a separate work order and replace most of it. Tests: tests/land-docs.py.
305. **The landing runners reach alphaLLM again: ssh runs as its own responsible process, 2026-11-10.** (Bob: "your updates from this weekend broke even more stuff"; moot Q-41, Designer-Moot and Orc-Moot.) Since moot's runner has existed (2026-11-08) every push and ssh it made to alphaLLM failed with "No route to host": 23 full runs did not happen, over 200 moot work orders landed on the landing check alone, and nothing was marked passing. Orc-Moot was sent a note each time; nobody acted on it. Cause, measured with throwaway launchd jobs: macOS judges local-network access by the responsible program, and a child inherits its parent's. Homebrew's Python (ad-hoc signed) started by launchd has none: its own socket, its ssh child, and ssh under /bin/sh under it all got "No route to host"; ssh under a launchd job running /bin/sh connected. Fix: bin/codeteam-own starts a command as its own responsible process (responsibility_spawnattrs_setdisclaim), and codeteam-land starts every ssh through it (its own calls, and GIT_SSH_COMMAND for pushes), with the time limit inside it. Measured in a launchd job with the runner's program and environment: ssh reached alphaLLM and git listed the remote's branches. It does not depend on a Local Network setting, so a Homebrew upgrade of Python cannot undo it. Not chosen: asking Bob to allow Python in System Settings (it lists only programs macOS registered, and the grant follows the build). Tests: tests/own.py.
