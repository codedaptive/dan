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

8. **The loop polls herdr every 2 s** (agent list + pane list) instead of subscribing to events.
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
