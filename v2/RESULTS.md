# codeteam v2: what ran overnight and what it showed (2026-10-24, 03:20-05:00)

Everything ran on the made-up smoke project (`~/devlop/sandbox/smoke-project`, team folder
`~/devlop/sandbox/team-smoke`). Nothing touched moot, aimodel, bench, forge or fulcrum, apart from
one shared-file change, listed at the end.

## 1. herdr's building blocks, checked by hand first

| Check | Result |
|---|---|
| A Claude session started through your claude-home launcher, in a herdr pane | detected as `claude` within seconds |
| Name it, prompt it, wait for the turn | `agent rename`, `agent prompt --wait` returned `idle` after the answer |
| A permission dialog | state `blocked` at once; `agent prompt` refused (`agent_blocked`) without typing; Esc cancelled it |
| /exit | the agent left; the pane returned to its shell |

## 2. The smoke team on codeteam v2

Orc-Smoke (Sonnet 5.5) and two zone lanes, alpha and beta (Haiku 5.5), with a lane cap of 1, so
only one lane can be awake at a time.

| Run | What happened | Time |
|---|---|---|
| Task 1: specs ahead of code (alpha: empty-list errors, median; beta: empty summary, median in summary, which needs alpha's median) | Orc split it into two features; beta raised the cross-zone dependency with a `file:line` citation; alpha landed first; beta followed; Orc reported DONE to you with the commits | about 6 min |
| Task 2: new spec items (alpha: mode; beta: mode in summary), each zone updating its own spec | under the cap of 1: alpha woke, worked, went idle, was sent /exit after a minute, then beta woke and finished | about 9 min (including my fixes) |
| Driven compaction | `codeteam2 compact-now` queued /compact and the resume line; the loop typed /compact when Orc was idle, and the resume line after the compaction turn ended | under 1 min |
| Deliberate block: alpha asked you a question (its question tool) | herdr showed `blocked`; after 1 min the loop sent Orc-Smoke a NOTE and showed a herdr notification; I answered in the pane; alpha reported your answer | as designed |
| Task 3, after the fixes (new role text with no watchers, the v1-inbox bridge, turns proven by herdr's sequence number): alpha range_of, then beta range in summary | Orc started fresh for the mail, both features landed, and v1's PUSHED notes from push-up reached Orc through the bridge. The only leftover is the odd duplicate from channel reading (finding 10) | about 3 min |
| herdr server restart (`herdr server stop`, then `codeteam2 up --resume`) | herdr restored the layout (same workspace, tabs, panes and labels); Orc came back with `--resume` and answered from its own memory what tasks 1 and 2 had landed; the loop restarted | about 20 s |

## 2b. A copy of fulcrum (phase 7)

`~/devlop/sandbox/fulcrum-copy` was cloned from `~/devlop/fulcrum` at bbac6eed4. Its origin is a local
bare repo, so nothing can reach GitHub, and it uses the real team's read-only MOOT pin. The team is
Orc-Fulcrumcopy plus three package lanes (MindKit, SpineKit, FulcrumAI), with a lane cap of 2. The
mission was a read-only test baseline: every lane runs `make zone-test` once (xcodebuild through the
shared compile cache) and reports.

| Lane | Tests | Passed | Failed | Test time | Over 5 s |
|---|---|---|---|---|---|
| MindKit | 45 | 45 | 0 | 3.2 s | none |
| SpineKit | 380 | 377 | 3 | 1.8 s | none |
| FulcrumAI | 218 | 218 | 0 | 1.0 s | none |

It took 8 minutes from your request to the table for you, including one swap at the cap (FulcrumAI
out, SpineKit in). The 3 SpineKit failures are in the code, not the runtime: node delete tombstone,
privacy downgrade retraction, and integrity repair retraction. They may be real, or a sign that
the MOOT pin I chose last night (53c62ab074, by date) is not the one the code expects. The SpineKit
lane's report is `team-fulcrumcopy/workcrews/SpineKit/ledger/reports/baseline-zone-test.md`.

## 2c. The repeatable run

`python3 v2/smoke/run.py --name smokerun` builds a fresh project and team from nothing, sends task 1
and checks the result. At 04:20 it passed in 237 s:
- the orchestrator reported DONE to Bob;
- the suite passes on main (9 tests);
- main has the two feature commits, and this time the orchestrator also pushed them to the project's
  origin.

5 of 16 messages were still waiting: duplicates from channel reading (finding 10). The team was
then taken down with `--close`.

After the role files were also rewritten to say "read messages from the [codeteam] prompts, each
once", a second run at 04:26 passed in 241 s. That run had 11 tests on main, the two feature commits,
and 2 of 13 messages left waiting (down from 5 of 16).

## 2d. The full factory flow: exchange, Kong, integration, Nagatha, main

`python3 v2/smoke/run.py --name smokefab --factory` runs the same task on moot's flow. The lanes push
up to exchange, and Kong (catalog agent, Opus) reviews each feature against the spec. Orc integrates
exchange into integration, which needs READY from Orc, Kong and Nagatha. Nagatha (catalog agent,
Opus) promotes integration to main, and Orc reports to Bob.

- First run (04:31): it reached main as 1813206, but needed two nudges from me. Both were runtime bugs,
  now fixed (findings 12-15).
- Second run (04:42): it reached main as b5b846d in 434 s. Kong cleared both features with
  `file:line` citations, and the suite passed on main (11 tests). It still needed one requeue by hand,
  for the broadcast bug (finding 15), which was fixed during that run.
- Third run (04:50, from scratch, no help from me): **PASS in 457 s**. Kong reviewed both features,
  Orc integrated with all three READYs, Nagatha promoted to main as 033534c, and Orc reported DONE to
  Bob. The suite passed on main, and 2 of 61 messages were left waiting (the known duplicates).

On main after the runs: 7 commits, one per feature (`git -C ~/devlop/sandbox/smoke-project log main`),
and the full suite passes (13 tests after task 3). Main is local only; Orc noted itself that origin was not pushed.

Counters from the run: 37 team messages. 12 were delivered as prompts by the loop and 18 were read
through `watch` before that path was closed (see finding 4). There were 9 session starts, 6 /exit
swaps and 5 exits answered automatically.

## 3. What the runs found, and what changed because of it

1. **The cap was bypassed by the orchestrator's own `launch`.** Its role file tells it to launch lanes,
   and both lanes started past a cap of 1. Now `launch` only asks for a lane and the loop starts it
   within the cap (`--now` overrides); lanes over the cap that sit idle are sent /exit.
2. **/exit stops on a dialog when background work runs** (a lane's mail watcher): "Background work is
   running... 1. Exit and stop tasks". The loop now recognises exactly that dialog after its own /exit
   and answers it; any other dialog is left for a person.
3. **A prompt typed during a session's first moments was lost.** herdr showed the fresh session idle
   before its startup turn began. The loop now waits for the first turn, and a prompt that starts no
   turn within 25 s is put back (up to 3 tries, then held with a NOTE to the orchestrator).
4. **Messages read through a tool's output are, rightly, not trusted.** A lane read a request in
   `watch` output and refused to act on it: it came "through a tool result rather than as a
   [codeteam] prompt". So in v2 messages reach a session only as `[codeteam]` prompts from the loop.
   `watch` (kept for v1 role files) now only says that mail is waiting. This is a strong argument
   for moot push: it delivers into the session's input, which is the channel the model trusts.
5. **The orchestrator looked for a message in v1's channel logs** and did not find it. v2 now also
   writes every message to the v1 channel log in v1's format; there are still no inbox files.
6. **Startup dialog:** "Allow external CLAUDE.md file imports?" stopped Orc-Smoke at launch (its
   `.claude` links point outside its folder). herdr showed it blocked within 3 s. v2 now approves
   each session folder for trust and for those imports before starting it.
7. **Messages to Bob** were routed to the orchestrator (no session is named Bob). They are now kept for
   you, shown by `codeteam2 status`, and raised as herdr notifications.
9. **Turns shorter than one poll (2 s) were missed**, so the loop thought a prompt "started no turn" and
   prompted the same message again. The orchestrator on the fulcrum copy saw #7 three times. Now a turn
   is also proven by herdr's `state_change_seq` moving since the delivery.
10. **Two paths to the same message give duplicate replies.** v1's role files tell lanes to read their
    channel log, and v2 also prompts the message, so SpineKit answered #3 twice. The fix is v2 role
    templates that drop the watcher and channel-reading steps (one of the next steps; not done tonight,
    because it changes the templates every team uses).
12. **Kong would not review without the graft graph** in the exchange worktree, because its rules forbid
    text search. moot's exchange has one. `codeteam2 up` now builds it for factory teams, kept out of git
    through `info/exclude`, so exchange stays clean.
13. **`TO` can list several sessions** (`Nagatha,Kong`, as v1 allows). v2 had sent the integrate
    request to the orchestrator itself. Now each named session gets its own copy.
14. **The channel-log mirror must be exactly v1's line.** v1 parses General for READY lines, so a `#id`
    prefix could break that. The prefix was removed.
15. **Broadcasts (v1's `to all`)**: the orchestrator always gets them, as in v1. Every other session
    gets them as prompts only while awake, and a broadcast never starts a session. Before the fix, Kong's
    READY reached Nagatha as a record only; she waited and the promote deadlocked.
8. **A blocking watcher with the old code kept grabbing mail** after a fix, because it was a
   long-running process loaded before the change. That's worth remembering for any live upgrade: stop
   the watchers (`pkill -f "codeteam2 watch"`) after changing `cli.py`.

## 4. Not as planned

- **`mcp = false` did not keep the smoke sessions out of the moot memory estate.** The mootx01 plugin
  is a global Claude Code plugin, so it loads regardless of `--mcp-config`. The smoke sessions filed a
  few memory pairs (subjects with "smoke", "alpha", "beta"). Turning it off for a team would need the
  plugin disabled in that team's settings; I haven't done that.
- **The stop hook's "no moot note filed" reminder fired for the lanes**, as in v1. That's expected.
- **Not done tonight:**
  - events instead of polling;
  - the moot push transport, which waits on moot.

## 5. The one change outside v2

`share/claude-hooks/zone-guard.py` now calls `$CODETEAM_BIN` for `say` and `compact-now`, falling back
to v1's `codeteam` when it is unset, which is the case for every v1 session. Its tests still pass. The
running v1 teams are unaffected.

## The plugin phase (2026-10-25)

Unit tests: 27 pass (the loop's rules, the loop itself against a fake herdr, the plugin layer, the store).

| Run | Delivery rule | Result | Time | Prompts for messages |
|---|---|---|---|---|
| `smokefab2` (10-24, before) | one message per prompt | PASS | about 457 s | 59 for 59 |
| `plugbatch` (basic flow) | everything waiting in one prompt, 30 s gather | PASS | 309 s | 6 for 13 |
| `plugfab` (factory flow) | the same, gather on every hop | PASS | 709 s | 31 for 53 |
| `plugfabb` (factory flow) | gather only for cold sessions (idle > 240 s) | PASS | 352 s | 44 for 58 |

- Bundles seen in the logs: `deliver #5 PUSHED, #6 PUSHED, #7 DONE, #8 DONE to Orc-Plugbatch`, and three READYs
  reaching the orchestrator or Nagatha in one prompt.
- The smoke runs keep sessions warm (hops seconds apart), so they show the gathering cost more than its saving.
  The saving is for real teams' cold wakes (v1's measurement: lanes waking on mail after 5-30 minutes, a third of spend).
- The plugin, linked in the `codeteam` herdr session: the board and the say prompt open as plugin panes, show the
  smoke team, and close cleanly (`q`; empty message: nothing sent).
- Found and fixed: `down` raced the loop (a prompt and an /exit in the same second). Decision 34.

## Finishing the build (2026-10-26)

Unit tests: 43 pass (rules, the loop against a fake herdr, typing guard, ride-along, idle exit, first-prompt mail,
first-turn proof, patrol, the plugin, launch parity with v1, role rewrites, the entry point under Python 3.9).

All runs in a separate herdr session, `codeteam-test`, on sandbox teams. Nothing real was touched; forge's loop
kept running in `codeteam`.

| Run | Result | Time | Prompts for messages | Mail in first prompts |
|---|---|---|---|---|
| `fina` (basic flow) | PASS | 248 s | 6 for 10 | 3 |
| `finfab` (factory flow) | PASS | 626 s | 35 for 50 | 3 |
| `finfabb` (factory, first-prompt wording fixed) | PASS | 352 s | 33 for 49 | 3 |

`smoke/restart_test.py` on `fina`, final run: all PASS.

| Check | Result |
|---|---|
| Typing guard | Mail held while 35 characters sat unsent in the orchestrator's input box (board: TYPING); delivered and answered 6 s after the box was cleared. |
| Loop killed | `ensure-loop` brought it back in 3 s. |
| herdr server stopped | Server, loop and orchestrator (resumed) back in 4 s, through ensure-loop and the plugin's autostart. |
| Message after the restart | Answered in 6 s (116 s before fix 55). |
| `down` | Hands the team back to v1: markers cleared, v1's `wake --plan` no longer stands aside. |

Scale:
- herdr CLI calls take about 8 ms each, and a tick makes three plus one screen read per delivery.
- The loop's own work for 45 sessions and 300 waiting messages (fake herdr): median 4.4 ms a tick.
- A moot-size team is well inside the 2 s poll. Not run live at that size: Bob said no other teams yet.

Found and fixed during these runs:
- codeteam2 under macOS's Python 3.9 ran v1's CLI (decision 54).
- A resumed session's first turn went unseen and held its mail for 2 min (decision 55).
- A held delivery was logged every tick.
- With its mail in the first prompt, a lane once skipped its request lead and edited its own checkout (the
  orchestrator caught it). The first prompt now names the role's procedure; on the next factory run the lane
  went through a request lead.

## BUG #760: mail re-typed into working sessions (2026-11-01)

Bob's report: moot's lanes had "died": three prompts started no turn, then a NOTE to Orc-Moot on every retry.
The diagnosis (Orc-Codeteam, `design/Orc-Codeteam/ledger/reports/bug760-diagnosis.md`) found the lanes were not
dead. What was seen:

- moot's loop log has 2,395 "no turn after 3 prompts; held" lines (the diagnosis's total). All of them were for
  lanes herdr showed `working`, none idle: GeniusLocusKit 879, moot-mgr 774, ConvergenceKit 373, PersistenceKit
  142, mootx01 83, Mootx01-App 66, CorpusKit 26, LocusKit 24, tooling 23, AriaMcpKit 2. These per-lane counts, as
  the diagnosis lists them, sum to 2,392, not 2,395; the 3-line gap is in the diagnosis and was not
  re-counted here.
- Coord-GeniusLocusKit's transcript holds the bundle with #4186 as 116 `user` records (plus 85 `last-prompt`
  and queue records). The loop delivered it at 01:34:54 and again about every 30 s after (codeteam2.log lines
  9543, 9872, 9902, 9927, 9953, 9984, ...). Each copy ran as a real turn.
- The cause: Claude Code 2.1.307 records a long typed prompt as `<pasted_content id="189a"> [codeteam] ...`.
  `transcript_state()` counted only a user record whose text starts with `[codeteam]`, so the prompt never
  registered: `last_prompt` did not move, `between_turns()` did not clear `awaiting_turn`, and the mail was
  redelivered. From attempt 3 each message was marked held with its own NOTE, and held mail counts as pending,
  so the next tick typed it again.
- Other teams: tessera 4,002 held lines, aimodel 13, codegraph 12, codeteam 27 (10-30); forge and bench none.

Fixed by decision 106.

## The deck (2026-11-02)

The deck is `codeteam2 deck` (v2/codeteam2/deck/: app.py, collect.py, model.py, render.py; decisions 109-121).
Request: Bob #1157; Orc-Codeteam REQUEST #1159. Spec: design/Designer-Codeteam/specs/SPEC-deck-2026-11-02.md; ruling S-15.

Machine: this Mac, load averages 42-130 during the runs. Tree: unit/v2/deck (`git log` of that branch lists the commits;
the code measured is named per result). Tests at 5d0f87c: `python3 -m pytest -q v2/tests` -> `208 passed, 16 subtests
passed in 4.95s` (before the deck's tests: `89 passed`); `v2/tests/test_deck.py` -> `119 passed, 16 subtests passed in
2.61s`, slowest 0.21 s.

1. **`--json` over every team** (live manifests, read-only).
   - First build: 19.4 s (`took_s 19.447`; CPU 1.76 s): `build_procs` ran a regex per process per worktree
     (118,541 searches, 15.4 s). Fixed (substring prefilter; ps and herdr concurrently).
   - At the final code: `collect(teams_dir="/Users/bob/devlop/codeteam/teams")` with
     `CODETEAM_SLOT_DIR=/Users/bob/devlop/codeteam/run/slots`: 8 teams, 39 of 39 herdr agents listed, `took_s 1.092`,
     1.50 s wall including imports, errors []. `codeteam2 deck --json` from the worktree reads the worktree's
     teams/ (its tessera.toml predates Kong), 1.67 s wall.
   - Slots show `?`: the zone lane's S-15 holder record is not on this branch yet (expected by S-15).
2. **Each flag live, scratch team** `deckscratch` under workcrews/v2/scratchpad/deck/scratch, its own herdr
   session `deckscratch`, real Claude Code sessions (Haiku): orc, alpha (bypass), beta (default permissions). No
   loop ran there: a stand-in recorded herdr status and state_since into state.json every 2 s, as the loop does;
   mail was added and held through the Store API, as `say` and the loop do. A poller ran collect() every 2 s.
   - permission dialog: beta on a real Bash permission dialog; herdr blocked 15:59:17, deck `blocked` the same
     refresh; the 2-min blocked alert at 16:01:18 (state_since 15:59:17 + 120 s).
   - background agent while the parent's turn ended: alpha's turn ended about 15:59:12 with herdr working; deck
     `between turns` at 15:59:14.
   - silent subagent: Claude Code's Bash tool caps a foreground call at 600 s and then backgrounds it, writing a
     transcript record, so one tool call cannot stay silent 13 min (two attempts were cut at 10 min). Run with the
     deck's `stall_s` lowered to 480 and a 540 s sleep: last write 16:56:39, `stalled` and its alert at 17:04:40;
     on the earlier code 16:12:12 -> 16:20:16; cleared when the tool result was written. The 12-min default is
     unit-tested.
   - mail to a blocked session: mail waiting 1 at once; marked held 15:59:44, `held` and its alert at 15:59:46;
     dropping a held message cleared it within 4 s.
   - 1 GB in a worktree's cargo-target, alert lowered to 0.5 GB, scanner every 30 s for the test: `build_output`
     alert 38 s after the file was written (scan interval plus du).
   - Observation: for one refresh right after a prompt is delivered, before its transcript shows the new turn,
     `between turns` can show (seen twice, 2-6 s).
3. **Spot check** (`scratchpad/deck/acc3.py`): context %, cost and mail waiting for orc, alpha and beta read
   from their sources (last status-line record for the sid; COUNT over messages.db) against the deck: all three
   match exactly (3%/3%/3%; $0.001940485, $0.010908095, $0.002034485; mail 0, 0, 1).
4. **An hour beside the teams**: the curses deck over the live manifests in a 120x50 pty (`scratchpad/deck/acc4.py`),
   `ps -o time,rss` at 1 min and 60 min.
   - First build: 0:03.17 -> 2:50.75, 4.7% of a core; RSS 46.2 -> 67.5 MB. Over budget; fixed (decision 118).
   - Final cadence code (7cdfa36; pruning added later changes memory only): 0:01.51 -> 1:01.09 over 59 min,
     1.68% of one core; RSS 51.5 -> 67.2 MB. Budgets: under 2%, under 150 MB. 8 teams, 36-39 live sessions.
   - The deck quits on `q` at once (exit 0).
5. **Nothing changes a team** (`scratchpad/deck/acc5_snap.py`): sha256 of every file in the scratch team folder
   (the deck's own v2/deck cache left out), the store's rows, and herdr's pane and agent records (status,
   revision, state_change_seq, completion_seq), taken with no deck (A), 2 min later with no deck (B), and after
   the real curses deck ran 2 min over the team (C). Every file's bytes, every row, every pane and agent record
   identical A=B=C. The only difference in either window is the mtime of `messages.db-shm` (same bytes), in the
   no-deck window too: SQLite readers (the fingerprint's own included) touch it.
   - Live teams: the hour runs wrote only the deck's cache `team/v2/deck/disk.json` in the eight team folders
     (the spec allows it); removed after.

## The deck's build-queue view (2026-11-03)

The deck's Builds panel (`codeteam2 deck`) read against zone's own build queue (`bin/codeteam-buildq`, started by
`zone-tool job submit`) on a scratch queue. Request: Orc-Codeteam REQUEST #1194 (Bob #1185, R-12). Spec:
design/Designer-Codeteam/specs/SPEC-build-queue-2026-11-03.md, "What the deck shows"; rulings S-16, S-19; decisions
123-133. Zone's runner: exchange 8e65b86, merged via lane/v2 ae32d85. Record: workcrews/v2/scratchpad/bq-live-run.txt;
drivers workcrews/v2/scratchpad/bq-live-tools/drive.py and deck.py.

Machine: this Mac. Tree: workcrews/v2/codeteam-v2-build-queue, unit/v2/build-queue; the code measured is at e092d64.
Gate there: `python3 -m pytest -q v2/tests` -> `312 passed, 49 subtests passed in 3.81s` (record bq-p2-full.txt),
slowest 1.28 s.

1. **Setup.** A scratch folder workcrews/v2/scratchpad/bq-live: run/queue, `queue.toml` with `budget = 2`, a load
   file, a throwaway manifest `scratchq` and a throwaway git worktree under it. Zone's own `bin/codeteam-buildq` ran
   with CODETEAM_QUEUE_DIR, CODETEAM_QUEUE_CONF, CODETEAM_BUILDQ_LOAD_FILE, CODETEAM_BUILDQ_TICK=0.2 and
   CODETEAM_BUILDQ_IDLE_EXIT=6; SECRET_SCRATCH was set in the submitters' environment, and the submitters' env was
   drive.py's ENV alone: those variables, PATH, HOME, CODETEAM_SESSION and SECRET_SCRATCH.
   - The deck was read with the collect() call that `codeteam2 deck --json` makes, over the scratch teams folder, with
     a stub herdr (deck.py). Neither the live manifests nor the live herdr server were read. The Builds panel was
     rendered at 120 and 80 columns.
   - The live run/queue, the live runner and every real team were never named.
   - Six jobs, each `zone-tool job submit --class <class> --key <key> -- sh -c "sleep <s>"`: full, post, pre, dev x3
     (dev2 and dev3 3 s, the rest 30 s). Tickets: `full 0 20261103-190345-d84612`, `post 0 20261103-190346-00c063`,
     `pre 0 20261103-190346-1b2b05`, `dev1 0 20261103-190348-b7e044`, `dev2 0 20261103-190348-523e15`,
     `dev3 0 20261103-190350-d265b3`.
2. **A: four started on their guaranteed shares, two dev queued.**
   - Status first line: `budget 7/2 load 1.0/36 swap 0.10/0.9`. Deck header line: `BUILDS  budget 7/2  load 1.0/36  swap 0.10/0.9`.
   - The budget is 7/2 in both: the guaranteed shares start over the budget.
   - Queued dev positions 1 (`523e15`) and 2 (`d265b3`) from the files match status's order.
3. **B: load file 99, swap 0.95, both guards on.**
   - Status first line: `budget 7/2 load 99.0/36 swap 0.95/0.9 HOLD dev HOLD load`.
   - Deck header line: `BUILDS  budget 7/2  load 99.0/36  swap 0.95/0.9 HOLD dev HOLD load`.
   - The deck shows `held load` on both queued dev jobs: `#1  run  team-codeteam  s-scratch  waiting 7s  start ?  held load`
     and `#2  run  team-codeteam  s-scratch  waiting 6s  start ?  held load`.
4. **C: every job done.**
   - Status: `budget 0/2 load 1.0/36 swap 0.10/0.9`. Deck: `BUILDS  budget 0/2  load 1.0/36  swap 0.10/0.9`.
   - The dev row shows `waits 24h 3: median 30s max 30s`, computed from the done files.
5. **D: the runner idle-exited (CODETEAM_BUILDQ_IDLE_EXIT=6).**
   - Status: `runner: not running`.
   - Deck: `BUILDS  no live runner (last beat 7s ago)`; the runner state is `stale`, with no budget or load numbers.
6. **env.** `'env' values in snapshot: False` at A, B, C and D.
   - Files left in the scratch queue folder: `['.lock', '.runner.lock', '20261103-190345-d84612.json',
     '20261103-190345-d84612.log', '20261103-190346-00c063.json', '20261103-190346-00c063.log',
     '20261103-190346-1b2b05.json', '20261103-190346-1b2b05.log', '20261103-190348-523e15.json',
     '20261103-190348-523e15.log', '20261103-190348-b7e044.json', '20261103-190348-b7e044.log',
     '20261103-190350-d265b3.json', '20261103-190350-d265b3.log']`.
7. **Seen and left as is.**
   - (a) Every job's team is `team-codeteam`. Zone's rule takes the first `team-<x>` folder in the worktree path, and
     the scratchpad sits under team-codeteam. This is a scratch-path effect, not a deck one.
   - (b) `start ?` on every queued job: there is no history yet, so the runner's estimated_start is null.
   - (c) beat_age_s was slightly negative at A, B and C (-0.118, -0.099 and -0.016 s): the runner beat after the
     deck took its time. A live runner's header does not show the beat age, so nothing on screen changes.
   - (d) The guard refused the commit, so the scratch repo had one staged file and no commit. Zone-tool needed only its
     git top level.
8. **Cleanup.** The runner exited by itself; no process with scratchpad/bq-live in its args afterwards. The scratch
   folder was removed with `rm -r`.

## The build queue: zone's runner, job verbs and codeteam-slot (2026-11-03)

Zone's acceptance records, moved here from zone/docs/build-queue.md by Bob's orders (#1243 point 3) and added by
Orc-Codeteam from workcrews/zone/ledger/reports/build-queue-records.md (rework 2, exchange 53012cdcbb). Request
build-queue (#1189, Bob #1185, R-12); decisions 134-160. The `scratchpad/...` paths below resolve only in zone's
unit worktree /Users/bob/devlop/team-codeteam/workcrews/zone/codeteam-zone-build-queue.

### (a) Acceptance runs, spec items 1 to 8 (2026-11-03)

Context: request build-queue (#1189, Bob #1185, R-12); spec `design/Designer-Codeteam/specs/SPEC-build-queue-2026-11-03.md`,
acceptance items 1 to 8; rulings S-16 and S-19; the queue's decisions 134-160. Machine: this Mac. Tree: the zone unit
worktree `/Users/bob/devlop/team-codeteam/workcrews/zone/codeteam-zone-build-queue`. Drivers in `scratchpad/acceptance/`
(gitignored, in that worktree).

Commits. Items 1 to 8 ran on 2026-11-03 from 15:01 to 15:23, after 3877d4a (14:47, the last of units A, B and C) and before 9294f53
(15:31, submit leaves cost to the runner) and 414e792 (15:57, the double fork and `hold`), so they ran on 3877d4a, with the
caveat that for items 1 to 7 9294f53's edit to `bin/zone-tool` (submit leaves `cost` null instead of presetting it) may already have
been in the working tree. Item 8's new run still shows every dev job at cost 1, the preset `zone-tool` wrote before that edit. Kong re-ran items 2 to 7 on exchange 8e65b86 (after 414e792) with these
drivers copied to its scratchpad, and they all passed (`exchange/Kong/ledger/reports/build-queue.md`, Part 2, Assessment 5);
items 1 and 8 were not re-run. The R-6 proof ran on eaf8c4d (see (b)). Nothing was re-run for this section.

All on scratch dirs: `CODETEAM_QUEUE_DIR=<scratch>/run/queue`, a throwaway git repo per run, `env -i` with a PATH that has no
codeteam bin, this worktree's `bin/zone-tool` and `bin/codeteam-buildq`, a scratch `queue.toml` with `load_max = 100000`
(except item 5), never a live team and never `~/devlop/codeteam/run`. The drivers are in `scratchpad/acceptance/`
(gitignored): `lib.sh` (setup), `a1.sh`, `a2-7.sh`, `a6.sh`, `a8.sh`, `r6.sh`, with `pick-records.py`, `burn.py`,
`table.py`; their logs are in `scratchpad/acceptance/logs/`. Every command is `bash scratchpad/acceptance/<driver>.sh`.
Machine load (`uptime`) was 50 to 76 throughout.

| # | Item | Command | Result | Load (uptime, 1 min) |
|---|---|---|---|---|
| 1 | A test behind a full queue never fails for time | `bash scratchpad/acceptance/a1.sh`: budget 1, ten `zone-tool job submit --class dev --key acc1-NN -- sleep 120`, then `zone-tool job wait <10th ticket> --max 60` in a loop | PASS. 19 waits answered `WAITING` (exit 4: `queued, number 9` falling to `number 1`, then `running for 0 min`, `running for 1 min`), the 20th answered DONE, exit 0, `zone-test: PASS (exit 0); record ...`. The ten jobs ran one at a time (starts at 2, 125, 248, 370, 492, 614, 736, 857, 979, 1100 s after submit; 122 s each, no overlap); the tenth's record says PASS, 120 s. Total 1222 s. Its estimated start was `unknown`: no history for ten distinct keys | start 51.1, end 52.1 |
| 2 | Killing the submitting shell does not stop a job | `a2-7.sh`: `zone-tool job submit --key acc2 --wait 100 -- sh -c 'sleep 8; echo built'`, SIGKILL of the submitter and its subshell once the job was `running` | PASS. The job stayed `running` after the kill, finished `done` exit 0, and `job wait` printed `built` and `zone-test: PASS (exit 0)`; the record says PASS, 8 s | 49.9 to 50.5 |
| 3 | Priority | `a2-7.sh`, budget 2: five dev jobs (`sleep 20`), then a post job (`sleep 5`), then a sixth dev job | PASS. Two dev jobs ran at once; the post job, submitted at 14 s, started at 14 s (its guaranteed share, with the budget full), before the three dev jobs that were already queued (they started at 24, 25 and 47 s) and before the newer sixth (47 s) | 51.5 to 61.1 |
| 4 | Borrowing; a full job takes its share | `a2-7.sh`, budget 6: eight dev jobs (`sleep 15`), then a full job | PASS. Six dev jobs ran at once (dev has no ceiling); the full job, submitted at 20 s, started at 21 s, over the budget; the seventh dev job had started at 19 s when a share freed, the eighth waited until 28 s | 61.1 to 72.0 |
| 5 | The load guard | `a2-7.sh`, `queue.toml` `load_max = 36`, `CODETEAM_BUILDQ_LOAD_FILE` with load 50 then 10: one dev job | PASS. At load 50 the job stayed `queued` with nothing running and `job status` read `budget 0/6 load 50.0/36 ... HOLD load`; when the file read 10 it started within a second and finished | 72.0 to 76.2 |
| 6 | Restart | `a6.sh`: budget 2, six jobs of 8 s, each appending one line to its own marker file; the runner killed with SIGKILL while two ran; restarted as launchd does: `env -i PATH=<the plist's> python3 .../codeteam-buildq --standby` from `/` | PASS. `job status` read `runner: not running` after the kill; the standby runner adopted the two running jobs; all six ended `done`, exit 0; each marker file has exactly one line (none ran twice) | 50.5 to 59.1 |
| 7 | A repeat is answered from its record | `a2-7.sh`: `zone-tool job submit --class dev --key acc7 --cached --wait 100 -- sh -c 'echo ran once'`, twice | PASS. The first ran (one job file, exit 0); the second printed `zone-test: PASS at 15:02 already recorded for this exact code; not run again`, exit 0, and the queue still held one job file | 50.7 to 51.5 |
| 8 | Throughput no worse than the 4 slots | `a8.sh`: 30 recorded zone-test-one runs (`pick-records.py`: the newest 30 distinct keys starting `one ` with a wall time of 5 to 300 s, from `.test-record-*.json` under `~/devlop/team-*`, read-only; 363 CPU seconds over 2307 s of recorded wall time), each replayed by `burn.py <cpu> <wall>` (that CPU over that wall). Old: `bin/codeteam-slot` from e71f92f with a scratch `CODETEAM_SLOT_DIR` and a stub `cargo` that is the burner, 30 started at once. New: 30 `zone-tool job submit --class dev` at budget 6 | PASS. Old, 4 slots: **735 s**. New, budget 6: **495 s** (6 running at once at the peak; includes about 25 s spent submitting the 30). The new queue ran six at once because every dev job costs 1 (the minimum cost, and decision 153) | old: start 50.6, end 71.8; new: start 71.8, end 69.6 |

Caveats. The load guard was raised (`load_max = 100000`) in every run but item 5: the Mac's own load of 50 to 76 is above the
default 36 and would have held all `dev` starts (decision 144). Item 8's two runs were back to back on a Mac whose load rose
from 51 to 72 meanwhile, so the ratio (495 / 735 = 0.67, close to 4 / 6) is the slot count, not a precise throughput.
Item 8's new run submitted run jobs (`zone-tool job submit`), not slot jobs through the new `codeteam-slot`.

### (b) R-6 proof: a gate through the queue (`docs/gate-change.md`, `bash scratchpad/acceptance/r6.sh`), 2026-11-03

Context: request build-queue (#1189), spec acceptance step R-6 (`docs/gate-change.md`), decisions 134-160. Machine: this Mac.

Steps 0 to 7 as written: `CT` is this worktree's `bin/codeteam`, a scratch folder, a throwaway team `gatedemo`, a seed with
a passing test at `kits/AKit/tests/a.sh`. The manifest's gate is `make zone-test ZONE=kits/AKit ZONE_JOB_WAIT=0`; the
push-up ran with `MAKEFILES=<worktree>/zone/zone.mk`, `CODETEAM_HOME=<worktree>`, `CODETEAM_QUEUE_DIR=<scratch>/run/queue`
and `CODETEAM_BUILDQ_IDLE_EXIT=5`, under `env PATH=/usr/bin:/bin`. Run on commit eaf8c4d (the review rework: the runner
started by a double fork, `ZONE_JOB_WAIT` default `auto`; the gate passes `ZONE_JOB_WAIT=0`) on 2026-11-03 at 16:00 (runner
load reading 48.7); log `scratchpad/acceptance/logs/r6-eaf8c4d.log`.

    pushed feature gate1 to exchange as abd1ccd39f
    {'commit': 'abd1ccd39fde1338037dc66415b24cad5e6361ac', 'git': 'git version 2.53.0 (/opt/homebrew/bin/git)', 'python3': 'Python 3.15.0 (/opt/homebrew/bin/python3)'}

The gate really went through the runner: the scratch queue held one job file, `kind` run, `class` full, `state` done, `exit` 0,
`result` PASS, `fallback` false, whose log reads `test-one: run bash kits/AKit/tests/a.sh`, `a.sh: ok`, `test-one: 1 passed,
0 failed`; the runner's `queue-runner.json` read `load` 48.7 with `load_hold` true, so the `full` job started under its
guaranteed share while the guard held `dev`. The runner (pid 27304, started by the gate's `zone-tool`) had parent pid 1 while
it ran (`ps -o pid=,ppid=` read `27304     1`), and exited by itself 5 s after the queue emptied. Teardown (step 7) removed
the team. Pins: `codegraph project list | grep -c gatedemo` read 0 before init, 3 after it (the three worktrees of the
throwaway team) and 0 after `codegraph project remove` of those three; the scratch folder was removed.

### (c) Read-once timings: one decision reads Q once (decision 160, Risk 1), 2026-11-03

Context: request build-queue (#1189), Risk 1 of Kong #1229, decision 160. Machine: this Mac.

One `codeteam-buildq --once` decision on a scratch queue of N finished slot job files (finished just now, so prune keeps
them), under `env -i` with a stub `tmutil` on PATH, before and after, three runs each in a row. Commits: before is the
runner at HEAD 2c93094, which listed and read Q again in each phase; after is the runner with the snapshot, which is
caad424 (the one commit after 2c93094 that carries it; build-queue.md names no commit for the "after" column). Load is
`uptime`'s 1-minute figure at the start of the measurement. Driver `scratchpad/k5/time.py`, runs in `scratchpad/k5/before.txt` and `after.txt`
(file times 2026-11-03 19:04 to 19:06).

| files | before (s) | load | after (s) | load |
|---|---|---|---|---|
| 0 | 0.24, 0.11, 0.12 | 34.5 | 0.37, 0.13, 0.10 | 32.7 |
| 1000 | 0.51, 0.62, 0.75 | 34.5 | 0.39, 0.24, 0.32 | 32.7 |
| 3000 | 1.97, 1.60, 1.44 | 33.9 | 0.67, 0.51, 0.60 | 32.1 |

At 3000 files a decision cost about 1.6 s before and about 0.6 s after (an earlier after run read 0.50, 0.28, 0.28 at load
32.3). Runs within a row vary with the machine's load; the first run of the 0-file rows includes a cold interpreter. The floor with no files is the interpreter's start.

## The build queue without a load guard: zone's no-load-guard (2026-11-04)

R-16 (Bob, 2026-11-04); decisions 186-192. Worktree workcrews/zone/codeteam-zone-no-load-guard, branch unit/zone/no-load-guard, base 3e6e662; exchange 2c828b3bae. Recorded by Orc-Codeteam from Coord-zone #1362.

### (a) Red before, green after (each `make -C <wt> zone-test-one DIR=<x>`, class dev)

- buildq-sched.sh on the old runner: `FAIL 9 ... heartbeat has load, load_max, load_hold`; `FAIL 33 load far over load_max never holds a dev start: AssertionError: D1 'queued', hold 'load'`; `FAIL 34 ... P1 'queued', hold 'load'`; `FAIL 47 ... holds {'D1': 'load', 'P1': 'load', 'F1': None}`; `FAIL 58 ... 'load_max': 10.0 ...`; 59 of 64 ok.
- zone-job.sh on the old zone-tool: `FAIL 06 header: budget and swap`, `KeyError: 'load'` at the status print; `FAIL 29 no traceback`.
- Final tree (b7ff175; 0d6d56c changes comment and doc lines only): buildq-sched.sh PASS 64/64, last script line `buildq-sched: all 64 checks ok`, 7 s wall, 7.2 s CPU at load 70.1; zone-job.sh PASS; zone-job-mk.sh PASS; buildq-restart.sh PASS 25/25; buildq-e2e.sh PASS 6/6; `DIR=zone` PASS, 21 passed, 0 failed.

### (b) The buildq-sched.sh flake (Orc-Codeteam #1342)

cli's failing run left no record or queue log: the push gate runs `for f in zone/tests/*.sh; do bash "$f" || exit 1; done` outside the queue (teams/codeteam.toml :31) and bin/codeteam :2364-2367 keeps only the last 15 lines of stdout then stderr. buildq-sched printed its 64 check lines at the end on stdout, so a FAIL below about check 50 never reached those 15 lines: that is why no case was printed. The load guard could not have caused it: every runner in the file is started with `CODETEAM_BUILDQ_LOAD_FILE`, `newsc` writes a valid file before any runner starts, no file is rewritten while a runner is live, and only sc_load set a low `load_max`; the real `os.getloadavg` was never read. The likely failing cases, under load 130-290, are the races listed in decision 192 (sc_order c11/c13/c14, sc_full c16, sc_est c32 when a 3 s job finished before the next decision's Python start; sc_warm c38 and sc_one c41/c43 on their 3 s bounds). Which one fired is not recoverable.

## deck-fixes: DISK and missing session metrics (2026-11-04)

Request: deck-fixes (Bob via Designer #1442, #1445, #1447); decisions 196-198. The live facts below are from the
lead's read-only diagnosis on this Mac, recorded in workcrews/v2/ledger/reports/deck-fixes-plan.md (15:38, and
15:4x for messages.db). No live team was read or written to reproduce them during implementation.

- **(a) DISK did not fit.** With all 8 teams measured, up to 5 worktrees per team and their wrapped build parts,
  the live snapshot's DISK box was 61 rows at 53 columns. A 60-row screen left about 20 rows for it. `_stack`
  showed a dock box whole or not at all, so DISK disappeared once the readings filled it. Decision 196 lays it out
  against the room left, keeping every team row before worktree and largest rows.
- **(b) The first readings arrived one team at a time.** The scanner's first pass ran one `du` per team in turn;
  moot's 413 GB took about 6 minutes (15:31-15:37). At Bob's look only codeteam had a `disk.json` (15:25, from an
  earlier deck), and a team without one had no DISK row. `_follow_teams` followed every snapshot team and collect
  read each team's `disk.json` on every refresh: the team set was not missing. A `deck codeteam` start or the `t`
  filter deliberately showed one team. Decision 196 gives every snapshot team a row, `not measured yet` until
  its first reading.
- **(c) Designer-Moot's metrics were filed under its current folder.** Session
  `6752b354-33f3-4115-a4ef-568ed3017623` launched in
  `/Users/bob/devlop/team-moot/design/mootx01-ee-develop_1.1.x`. Its transcript, found through `state.json`, was
  current and its tail named cwd `/Users/bob/devlop/team-moot/exchange/mootx01-ee-integration-exchange`.
  The status-line writer files records under the current cwd's basename: this session's records were in
  `mootx01-ee-integration-exchange.jsonl` (also `workcrews`, `ledger`, `reports`, `team`, ... logs), with context
  19%, cost $19.31 and `workspace.project_dir` still the launch folder. `_find_metrics` tried only logs named for
  the launch folder and its worktree root, missed the sid, and left every metric cell unknown. Decision 197 also
  checks logs named for the transcript tail's last non-empty cwd and its worktree root; the newest candidate record
  wins, with the winning log and associated root used for seat cost. Context and cost come only from that status-line
  record, not transcript usage tokens.
- **(d) Moot's `✉289` was mostly parked broadcasts.** The read-only `messages.db` check found 287 queued RULINGs
  to `all` over 28 targets, plus 2 queued REQUESTs to one target. Decision 198 counts waiting broadcasts apart
  (a RULING, or a message to `all` in any case) and shows them as dim `◎n`. The snapshot adds team
  `broadcasts_waiting` and session mail `broadcasts` and `oldest_mail_s`; existing waiting totals, held counts
  and oldest-waiting ages still cover queued and held non-RUNTIME mail and broadcasts. The mail age excludes broadcasts.

## deck-motion: Acceptance 4 with motion on (2026-11-04)

Machine: Apple M5 Max, 18 logical CPUs, 128 GiB RAM, macOS 27.2 arm64; Homebrew Python 3.15.0.
Tree: unit/v2/deck-motion, tip `888a71a554fc3368958da782dc7618b422394d81`. Concurrent uncommitted edits
in the four deck Python files and test_deck_turns.py were comment/docstring-only in the inspected diff.
Run: 19:28:26.959 to 20:28:27.044 local time (UTC-06:00). Load averages (1/5/15 min) at launch:
65.84 / 71.93 / 74.21; at the final samples: 67.40 / 68.54 / 72.46.

- **Estate and path:** two parallel 120x50 ptys, `TERM=xterm-256color`, normal `app.main()` curses path,
  default 2 s refresh; A with motion enabled at 6 fps, B with `--no-motion`. Each synthetic estate has 8
  throwaway teams, 60 sessions (54 working, 6 idle), 20 running subagents, manifests, state.json, transcripts
  initially over 64 KB, status-line logs, messages.db stores and worktree folders. B uses the same generated
  layout and workload with its own absolute paths. **Herdr is stubbed**: only pane/agent lists are answered;
  no herdr server or session was contacted. Collect, model, render, motion and the disk scanner are real;
  teams, metrics, projects, queue/config and disk caches all resolve inside the synthetic estate. No live
  team was used. The driver sent `j`, `k`, `a` after 10 s and `q` at the end.
- **Feed:** a separate, unmeasured writer fed both estates every 2 s (1,801 ticks, 0 through 1,800): new
  transcript turns with tool calls/results and output-token usage for all sessions, a compaction every 120
  ticks, moving context/cost status-line records, current subagent transcripts and heartbeats, and new mail
  to each team's orchestrator. Message ids only grow. The collector's once-per-minute audits (59 per run)
  retained 8 teams / 60 sessions / 54 working / 20 agents, saw advancing mail ids and changing context
  targets, and recorded no errors; neither driver produced a deck error log. Both estates have 8 disk caches.
- **Measure:** `ps -o time,rss -p <pid>` at the shared start plus 60 s and 3,600 s. CPU share is
  `100 * (CPU60 - CPU1) / actual elapsed wall seconds`; RSS below is ps's KiB (1,024 bytes).

| Run | PID | CPU at 1 min | RSS at 1 min (KiB) | CPU at 60 min | RSS at 60 min (KiB) | Sample elapsed (s) | One-core share | RSS at 60 min (MB, decimal) | Exit after q |
|---|---:|---|---:|---|---:|---:|---:|---:|---:|
| Motion on, A | 37366 | 0:02.38 | 42,320 | 2:30.23 | 54,976 | 3,539.968 | 4.1766% | 56.2954 | 0 |
| --no-motion, B | 37370 | 0:02.05 | 41,600 | 2:13.10 | 54,656 | 3,539.969 | 3.7020% | 55.9677 | 0 |

Motion-on minus no-motion: **0.4746 percentage points of one core**, 16.80 additional CPU seconds between
samples, and 320 KiB (0.32768 MB) additional RSS at 60 min. This is the paired-run difference, not an isolated
measurement of individual effects. The writer also exited 0.

**Verdict: FAIL Acceptance 4's CPU budget.** Motion on is 4.1766%, above the required under 2% of one core;
the no-motion control is also over at 3.7020%. **PASS RSS:** motion on is 56.2954 MB, under 150 MB (control
55.9677 MB). **64 KB tail retained:** `collect.TAIL = 65536` (collect.py:35), recorded by both drivers;
no product code or tests were changed for this measure. Stopped after recording the over-budget result;
no frame-rate or effect changes were made.

Under R-17 as amended (Bob, 2026-11-04 night; Designer RULING #1517), the CPU figure is measured and recorded,
never a gate: the 4.1766% and 3.7020% above are the record, not a failure of the feature.

Scripts and receipts are under `/Users/bob/devlop/team-codeteam/workcrews/v2/scratchpad/deck-motion/`:
`measure.py` (paired ptys and ps samples), `driver.py` (normal app path and directory redirection), `writer.py`
(estate builder/feed), `verify.py` (audit summary), and `wait_result.py` (event-driven wait). Inputs and command
lines: `inputs.json`, `running.json`, and each estate's `driver-config.json`; figures: `samples.jsonl` and
`results.json`; feed/audit evidence: `writer-ticks.jsonl`, `verification.json`, and each estate's
`collect-audit.jsonl`. Estates: `estate/A/` and `estate/B/`. Reproduce in a fresh scratch directory with
copies of the scripts using `/opt/homebrew/bin/python3 <scratch>/measure.py --code <worktree> --scratch <scratch>`.

## deck-collect-cost: the no-motion deck at 60 sessions (2026-11-04/05)

The work made the `--no-motion` deck cheaper on deck-motion's 60-session feed, with the `--json` snapshot and
SPEC-deck's read rules unchanged. Under R-17 as amended (Bob, Designer RULING #1517; S-27, S-29), which replaced
S-26, CPU is measured and recorded, never a gate: the measure, **1.85% of one core, RSS 114 MB**, is the record,
with no target and nothing for Bob.

- **Setup.** The measure driver from deck-motion, copied to `workcrews/v2/ledger/reports/deck-cost-driver/`
  (`measure.py`, `driver.py`, `writer.py`; `profile.py` and `callees.py` added). A synthetic estate: 8 throwaway
  teams, 60 sessions, 54 working, 20 subagents running, herdr stubbed. Every transcript is fed a new turn every 2 s,
  and each orc gets one mail every 2 s, which is never delivered. The real `app.main` path runs in a 120x50 pty for
  one hour, with CPU taken from `ps` at 60 s and 3600 s. No live team was touched. Machine: Apple M5 Max, 18 CPUs,
  128 GB.
- **Final measure: base and tip side by side under one load** (`measure.py --compare`; one writer feeds both
  estates). Load averages were 59.2/62.1/69.5 at the start and 54.2/61.6/64.2 at the end.

  | Tree | CPU, share of one core | RSS at 60 min | collect | render | draw | other |
  |---|---|---|---|---|---|---|
  | base 8b42207 | 3.30% | 55.8 MB | 2.95 | 0.10 | 0.04 | 0.21 |
  | tip 0ef008f | 1.85% | 114.0 MB (83 MB at 60 s) | 1.34 | 0.11 | 0.05 | 0.35 |

  - The phase columns are main-thread CPU from the driver's timers. "other" is the rest of the process: ps runs in
    a pool thread, plus the pool, the disk thread and the curses wait loop.
  - The base measured alone an hour earlier gave 3.27% (RSS 57.7 MB; load 73.8/69.8/67.3 -> 65.7/69.2/72.2).
- **The profile** (`profile.py`, collect plus render.render in-process, thread CPU inclusive, % of one core).
  - On the base, collect was 2.45 and render.render 0.10.
  - Within collect, the transcript tails took 1.29: `tail_records` parsed the whole 64 KB, and
    `scheduler.transcript_state` read and scanned it again on every change. The subagent tails took 0.17, the
    status-line follow 0.22, ps 0.15 and messages.db 0.14. The rest was under 0.1 each.
  - The messages.db summary grows over the hour: at 1501 rows `read_messages` took 6.9 ms, which for 8 teams every
    5 s is 1.1% of one core.
- **What was tried, in order** (decisions 211-214):
  1. Transcript and subagent tails kept as incremental 64 KB windows, with the turn state taken from the window
     (211-212). In-process collect went from 2.45 to 1.55; a 6-minute real-deck run gave 1.72%.
  2. The messages.db summary kept incrementally (213).
     - The first design, a treap of row bitsets, measured 1.98% over the hour. It kept every row ever written,
       with O(n^2) bits: RSS went from 78 to 136 MB in the hour, and 19.8 MB were held for 5000 old rows. It was
       replaced.
     - The kept design holds only the rows that can count (those in the window or waiting) as compact tuples. Its
       margin corrections are exact and the waiting counts are incremental. A recompute takes 2.1 ms at 1800 rows
       (the old path took 8.0 ms), with the C-level change-detection fetch as its floor.
  3. Three exact cuts (214): `recent_tools` stops after n calls, newest first; the second status-line pass runs
     only when the transcript's cwd adds a log; the tail windows read with `pread` and slice their records.
  - **Not taken:**
    - Reading less often than the spec's cadence.
    - `/bin/ps` instead of `ps`: 3.95 vs 4.04 ms, no gain; the cost is decoding 567 KB.
    - Reusing the messages.db URI by inode: not exact when a symlinked parent is retargeted.
    - An `_epoch` memo alone: it saved 17%.
    - GC tuning: GC was 0.07.
- **What the 1.85% is now.**
  - The records actually appended every 2 s to 60 transcripts and 20 subagents, parsed: `_tail_window` about 0.26.
  - The status-line follow, about 0.19.
  - ps every 5 s: about 0.16, mostly decoding.
  - The messages change-detection fetch: about 0.15-0.3, growing with the held rows.
  - Building 60 rows every 2 s, team flags, render and draw.
  - No single remaining item is above about 0.3.
- **The spec's rules are unchanged.**
  - Read-only.
  - The 64 KB tail: first reads and rebuilds read at most TAIL+1 bytes; later reads take only the appended bytes.
  - ps every 5 s, the session sources every 5 s, state.json every refresh, messages.db every 5 s, recomputed each
    minute regardless.
  - The `--json` snapshot is held by `test_json_snapshot_golden_and_warm_cache_after_appends` against
    `v2/tests/deck_snapshot_golden.json`, made from the base code, plus the seeded equivalence tests.
- **Tests.** `make zone-test-one DIR=v2/tests` passed: 444 passed and 1242 subtests (base: 432 and 425).

## deck-motion merged with deck-collect-cost: motion on and off (2026-11-05)

Machine: Apple M5 Max, 18 logical CPUs, 128 GiB RAM, macOS 27.2 arm64; Homebrew Python 3.15.0.
Tree: unit/v2/deck-motion, tip `3512136c8823be5c0317bd61084531cda48d2030`, including deck-collect-cost,
at `/Users/bob/devlop/team-codeteam/workcrews/v2/codeteam-v2-deck-motion`; clean before and after the hour.
Run: 01:45:52.948 to 02:45:53.115 local time (UTC-06:00). Load averages (1/5/15 min) at launch:
72.10 / 76.12 / 80.93; at the final samples: 80.99 / 81.51 / 83.00.

- **Estate and path:** two parallel 120x50 ptys under one load, `TERM=xterm-256color`, the normal
  `app.main()` curses path and default 2 s refresh; A with motion enabled at 6 fps, B with `--no-motion`.
  Each separate synthetic estate has 8 throwaway teams, 60 sessions (54 working, 6 idle), 20 running
  subagents, manifests, state.json, transcripts initially over 64 KB, status-line logs, messages.db stores
  and worktree folders. **Herdr is stubbed** for pane/agent lists; no server or live session was contacted.
  Collect, model, render, motion and the disk scanner are real; teams, metrics, projects, queue/config,
  disk caches and error logs are redirected inside the scratch estates. No live team was used or changed.
  The driver sent `j`, `k`, `a` after 10 s and `q` at the end; both runs recorded `TAIL = 65536`.
- **Feed:** one separate, unmeasured writer fed both estates every 2 s (1,801 ticks, 0 through 1,800):
  transcript turns with tool calls/results and output-token usage for all sessions, a compaction every
  120 ticks, moving context/cost status-line records, current subagent transcripts and heartbeats, and
  new, undelivered mail to each team's orchestrator. Each run's 59 collector audits retained 8 teams /
  60 sessions / 54 working / 20 agents, with advancing mail ids and changing context targets, and no
  errors. Neither estate produced a deck error log; both have 8 disk caches.
- **Measure:** `ps -o time,rss -p <pid>` at the shared start plus 60 s and 3,600 s. CPU share is
  `100 * (CPU3600 - CPU60) / actual elapsed wall seconds`; RSS below is ps's KiB (1,024 bytes).

| Run | PID | CPU at 60 s | RSS at 60 s (KiB) | CPU at 3600 s | RSS at 3600 s (KiB) | Sample elapsed (s) | One-core share | RSS at 3600 s (MB, decimal) | Exit after q |
|---|---:|---|---:|---|---:|---:|---:|---:|---:|
| Motion on, A | 58034 | 0:01.57 | 73,552 | 1:38.97 | 106,848 | 3,540.077 | 2.7514% | 109.4124 | 0 |
| --no-motion, B | 58035 | 0:01.31 | 73,136 | 1:22.18 | 107,120 | 3,540.074 | 2.2844% | 109.6909 | 0 |

Motion-on minus no-motion: **0.4669 percentage points of one core**, 16.53 additional CPU seconds between
samples; motion-on RSS at 3600 s is 272 KiB (0.278528 MB) lower. This is the paired-run difference, not an
isolated measurement of individual effects. The writer also exited 0.

Compared with the earlier records, the merged deck's 2.75% / 2.28% (motion on / off) is below deck-motion's
4.18% / 3.70% before the merge, while its no-motion figure is above deck-collect-cost's 1.85%; those earlier
runs had different machine loads, so this is a comparison of records, not a controlled cross-run attribution.

**Recorded, not gated, under R-17 as amended (Bob, Designer RULING #1517): CPU is measured and recorded,
never a gate; there is no budget verdict.** No product code or tests were changed for this measure.

Scripts: unchanged copies of `measure.py`, `driver.py` and `writer.py` from
`/Users/bob/devlop/team-codeteam/workcrews/v2/ledger/reports/deck-cost-driver/`, plus its `verify.py` and
`wait_result.py`, under `/Users/bob/devlop/team-codeteam/workcrews/v2/scratchpad/deck-motion-merged/`.
Command (default labels `motion no-motion`, default offsets 60 s and 3600 s; no `--compare`):

```sh
env PYTHONDONTWRITEBYTECODE=1 /opt/homebrew/bin/python3 /Users/bob/devlop/team-codeteam/workcrews/v2/scratchpad/deck-motion-merged/measure.py --code /Users/bob/devlop/team-codeteam/workcrews/v2/codeteam-v2-deck-motion --scratch /Users/bob/devlop/team-codeteam/workcrews/v2/scratchpad/deck-motion-merged
```

Outputs in that scratch folder: `inputs.json`, `running.json`, `samples.jsonl`, `results.json`,
`measure-process.log`, `writer-process.log`, `writer-ticks.jsonl`, `verification.json`, and
`motion-terminal.bin` / `no-motion-terminal.bin`; each of `estate/A/` and `estate/B/` contains
`driver-config.json`, `driver-phases.json` and `collect-audit.jsonl` alongside its generated estate.

## herdr-autostart-staff: the plugin's startup hook after the 2026-11-09 restart (2026-11-09)

What happened (read-only, live): `HERDR_SESSION=codeteam herdr plugin log` holds one record for codeteam.v2:
event `startup`, command `/bin/sh run.sh startup`, started 13:11:04 (the launchd-started server's start, herdr-server.log
19:11:04Z), finished 13:13:36, status `failed`, exit 1. Its stdout shows forge's `up` (Orc, Designer, Kong and Nagatha
resumed, loop running); its stderr is `subprocess.TimeoutExpired` from `ct2(... capture=True)` on
`up .../teams/moot.toml --resume --if-was-up` "timed out after 120 seconds". aimodel, bench, codegraph, codeteam and
tessera were never tried. So herdr did run the hook for a server started as a launchd job, and launchd's environment
and cwd were good enough for forge's `up`. The hook's output was only in herdr's in-memory plugin log. moot's
codeteam2.log shows its `up` starting staff from 13:12:33 until it was killed.

Verification of the fix (scratch, no herdr server touched): two throwaway teams in herdr session `bilby-scratch`
under /tmp/bilby-autostart/scratch, both autostart: `bilbybroken` (a manifest with no `repo`, so its `up` fails at once)
then `bilbyscratch` (valid, never up). The worktree's `v2/plugin/run.sh startup` ran from the plugin folder with the
variables herdr gives a startup hook (HERDR_PLUGIN_EVENT=startup, HERDR_SOCKET_PATH .../sessions/bilby-scratch/herdr.sock,
scratch HERDR_PLUGIN_CONFIG_DIR and HERDR_PLUGIN_STATE_DIR) and CODETEAM_HERDR_BIN=HERDR_BIN_PATH=/usr/bin/false:

```
2026-11-09 14:04:53 herdr session bilby-scratch: 2 autostart teams
2026-11-09 14:04:53 bilbybroken: failed (exit 1): manifest /private/tmp/bilby-autostart/scratch/broken.toml is missing 'repo'
2026-11-09 14:04:54 bilbyscratch: ok: bilbyscratch: was not up; left down
exit=1
```

The same lines were in `$HERDR_PLUGIN_STATE_DIR/startup.log`. The same run through main's plugin (unchanged code)
printed both teams but exited 0 and wrote no log. Continuation after a simulated timeout is covered by
`PluginTests.test_startup_goes_on_after_a_team_times_out`; it does not wait for a real timeout. A real autostart through a scratch herdr server was not run:
the plugin registry is global (`herdr plugin list`: codeteam.v2 linked to ~/devlop/codeteam/v2/plugin, main), so a scratch
server runs main's hook, and re-linking it to this worktree would change it for every live team. The live check comes
at the next herdr server start after a promote: `herdr plugin log list --plugin codeteam.v2` and `$HERDR_PLUGIN_STATE_DIR/startup.log` should name every
autostart team. No state folder for codeteam.v2 existed on 2026-11-09 (only plugins/config/codeteam.v2); herdr
creates it, so its path is read from the hook's environment, not assumed.

## up-killed-staff: a killed `up` and what the loop sees (2026-11-09)

What happened on moot (read-only): `team-moot/team/v2/codeteam2.log` lines 11527-11538 show six staff starts at 13:12:33-13:13:34. The plugin's startup hook killed `up --resume --if-was-up` at 120 s (D275). Its log shows the hook ran 13:11:04-13:13:36, exited 1 and raised `TimeoutExpired` after 120 s. `ensure-loop` started the loop at 13:11:04. The first tick's "all absent" state line came at 13:13:54; every other first tick in that log since 11-06 took 1-4 s. The tick observed at 13:11:05 and ran 2m49s: `state_since` was 13:11:05.155 (1794251465.155) on 17 lanes, the tick's `now` taken right after observe. The next tick at 13:14:26 saw the staff present. Pane labels and herdr presence were not at fault. state.json still had `starting_at` 2026-11-08 04:10:06 on orc, Designer-Moot, Nagatha, Perkins, Kong and Backporter. `up` saved state only at its end; the loop's whole-snapshot save would also have overwritten the starts. Without `starting_at`, `START_GRACE_S` did not cover them. The loop could start a booting claude again on mail before herdr showed it, and a later `up` had no grace check. Either could type `bash launch.sh` into its pane and mark first-prompt mail delivered to a prompt nothing runs. No duplicate happened on 11-09 itself.

Scratch check: a throwaway team `bilbykill`, from `v2/smoke/run.py`'s factory manifest (orc, Kong, Nagatha and two lanes), ran in its own herdr session `bilbykill`, built in ~/devlop/sandbox. `CODETEAM_CLAUDE_BIN` was a stub that stays running (no model spend), `CODETEAM_CLAUDE_JSON` a scratch file, and `CODETEAM_CODEGRAPH=/usr/bin/false`. A driver ran `codeteam2 up`, SIGKILLed it right after its first `start` line, then showed state.json, `Runtime.observe` (the loop's view), one `run --once`, mail for the started session and another `run --once`, then a second `up --no-loop`. Three runs, trimmed:

Before (base a52484a):
```
up killed (SIGKILL) 2.2s after it began, right after its first start line
log: 17:13:50 start Orc-Bilbykill in w1:p1
after the kill: state.json orc: starting_at=None sid=-
observe after the kill: {'orc': ('absent', 'w1:p1'), 'Kong': ('absent', None), 'Nagatha': ('absent', None)}
loop tick (mail for orc): start Orc-Bilbykill in w1:p1 with #1, #2 in its first prompt
second up: start Orc-Bilbykill in w1:p1 / start Kong in w1:p2 / start Nagatha in w1:p3
```

Fix, first commit (a631b3d):
```
up killed (SIGKILL) 2.5s after it began, right after its first start line
log: 17:15:45 start Orc-Bilbykill in w2:p1
after the kill: state.json orc: starting_at=17:15:43 sid=0677a284; Kong: starting_at=17:15:45 sid=a1ba29f1
observe after the kill: {'orc': ('absent', 'w2:p1'), 'Kong': ('absent', None), 'Nagatha': ('absent', None)}
loop tick (mail for orc): state: ... orc=absent   (no start)
second up: Orc-Bilbykill: started 10s ago; not started again / Kong: started 9s ago; not started again / start Nagatha in w2:p2
stub claude processes per session: {'orc': 1}
```

Final (9e69456):
```
up killed (SIGKILL) 1.2s after it began, right after its first start line
log: 17:21:26 start Orc-Bilbykill in w3:p1
after the kill: state.json orc: starting_at=17:21:26 sid=0aecd571; Kong, Nagatha: none
observe after the kill: {'orc': ('idle', 'w3:p1'), 'Kong': ('absent', None), 'Nagatha': ('absent', None)}
loop tick (mail for orc): state: ... orc=idle   (no start)
second up: Orc-Bilbykill: already running (idle) / start Kong in w3:p2 / start Nagatha in w3:p3
```

Reading: before, a killed `up` left no record. herdr had the pane but did not yet show the stub as an agent, the window a booting claude is in. The loop started orc again on mail, typing into its pane with #1, #2 in a first prompt nothing ran; the second `up` did the same. With a631b3d the record survives and neither the loop nor the second `up` starts orc again. That run also caught Kong killed between its record and `pane_run` (herdr's pane calls); 9e69456 labels the pane before writing the record. With 9e69456, a kill during the pane calls leaves no record and the second `up` starts Kong. Whether herdr showed the stub as an agent within 4 s varied: absent twice, idle once.

Unit tests: the 10 `-k killed_start` tests in `v2/tests/test_v2.py` (`KilledStartTests`).

Cleanup: the scratch herdr server stopped, its launchd job was booted out, and its plist, lock and ~/.config/herdr/sessions/bilbykill removed. No live team, loop or server was touched. The sandbox folders ~/devlop/sandbox/bilbykill-project, ~/devlop/sandbox/bilbykill-origin.git and ~/devlop/sandbox/team-bilbykill are left: the zone guard refuses deleting outside v2, so the coordinator can remove them.

## herdr-list-share: herdr list calls per second, before and after (2026-11-09)

Setup: A scratch herdr server, session `bilby-lists` (launchd job com.bob.codeteam2.herdr.bilby-lists, started by `Herdr.ensure_server`), reached only with HERDR_SOCKET_PATH unset. 7 workspaces `team0`..`team6` of 7 panes each, labelled `team<i>-s<j>`, plus 2 bare workspaces: 51 panes, 49 agents. Each agent pane ran a stub `claude`: a small C program that draws an idle Claude-like screen and sleeps (no model, no cost). herdr detected 49 agents, all idle. In three workspaces (21 panes) the stub was replaced by one that redraws a spinner line every 50 ms. Each agent was first renamed to its pane label, so neither version spent the run renaming.

Driver (a temporary script removed after the run): 7 processes, each a real `Runtime` from the code under test with a stand-in team whose sessions are its workspace's 7 labels, running `workspace()` then `observe()` every poll_s = 2 s (every list call a quiet tick makes), started 0.3 s apart; and one process calling the real deck `collect()` every 30 s (Bob's deck runs at `--interval 30`) with its default herdr session set to the scratch one. `CODETEAM_HERDR_BIN` pointed at a wrapper that logged each call's verb, then ran herdr. 120 s per run. Before: v2 and bin exported from 4fc9ff3 (the base); after: commit 049b9df.

| per second | before (4fc9ff3) | after (049b9df) |
|---|---:|---:|
| agent list | 2.79 | 0.03 (the deck) |
| agent get | 0 | 14.61 |
| pane list | 2.79 | 2.12 |
| workspace list | 2.76 | 2.09 |
| all herdr calls | 8.35 | 18.85 |
| agents visited by list handlers (calls x agents each visits) | 137 | 16 |

Raw counts: before 347 agent list, 347 pane list, 343 workspace list in 124 s; after 1827 agent get, 265 pane list, 261 workspace list, 4 agent list in 125 s.

Second pair, run later at load average about 400 (`uptime`: 396.36 317.33 253.78), on the final code 42df704 (049b9df plus the monotonic clock; the same calls): before 109 agent list, 109 pane list, 105 workspace list in 160 s (2.02 calls/s); after 819 agent get, 121 pane list, 117 workspace list, 4 agent list in 139 s (7.61 calls/s). Per loop tick, in every run: before 3 calls, one `agent list` visiting all 49 agents; after 9 calls, 7 `agent get` visiting one agent each (1827/261 and 819/117 both give 7.0 gets per workspace list). Calls per second track how fast the loops cycle, and that was set by the machine's load: the loops cycled in about 2.5 s (before) and 3.4 s (after) in the first pair, and 10.7 s (before) and 8.3 s (after) in the second.

After at poll_s = 6 (the stopgap teams ran for part of the day; the change does not depend on it), final code, same load window as the second pair: 392 agent get, 60 pane list, 56 workspace list, 4 agent list in 148 s (3.46 calls/s); still 7 gets per tick.

Per-call server cost, measured separately (the server's CPU from `ps` over N calls of one command; `ps` counts in 10 ms steps). Idle panes, 40 calls each: agent list 3.75 ms, pane list (all) 3.75, pane list --workspace (7 panes) 2.00, agent get 1.00, api snapshot 5.00, workspace list 1.00, and 0.50 with no calls. With 21 busy panes, 100 calls each: every command came out between 14 and 17.5 ms, with 3.3 ms per 50 ms idle slice (about 24 ms of background CPU per second): the busy panes' own drawing hid the differences. Wall time per call, 60 interleaved rounds, did not separate the commands either (workspace list median 197 ms, p25 74 ms, p75 346 ms, on a loaded machine).

Reading: the measured loops ask herdr only for their own agents, and agent visits per second fall by about 88%. The price is more, smaller calls: 9 per loop tick instead of 3. Cycle times moved with the machine's load in both directions, so these runs show no cycle cost from the change. `api snapshot` returns the whole session (agents, panes, tabs, workspaces) in one call; a shared snapshot would have been fewer calls, but every loop would hold every team's agents.

Not measured: the live server's own profile after the change (that is a live check, after promotion); real codeteam2 loops with full ticks (the driver ran the list part of a tick).

Cleanup: the scratch server was stopped (`herdr server stop`), its launchd job com.bob.codeteam2.herdr.bilby-lists booted out, and its plist and lock in ~/.local/state/codeteam2/launchd, ~/.config/herdr/sessions/bilby-lists and the rig's folder /tmp/bilby-lists removed; `pgrep -fl bilby-lists` then found nothing. No live team, loop or server was touched.

## deck-web: the browser deck's server, one tab, the live fleet (2026-11-13, D428)

Machine: Apple M5 Max (Mac17,7), 18 logical CPUs, macOS 27.2 arm64; Homebrew Python 3.15. Tree: branch deck-web at
35782ed (base e1bb59c), in `/Users/bob/devlop/team-codeteam/design/codeteam-deck-web`. Run by the deck-web request
lead at about 18:1x local time, on a loaded machine (the fleet's own builds running).

- **Path:** `measure_server.py` builds the real server (`build_server`, `Collector` at the default 2 s interval,
  motion on) over the live fleet's 10 teams, read only: its disk scanner is a subclass that never scans or writes.
  One headless Chromium tab (Playwright's chrome-headless-shell) opens the page and polls `/snapshot.json`.
- **Measure:** `ps -o cputime,rss` of the server process 10 s after the tab opened and 60 s later. The tab's own CPU
  is not counted.
- **Result:** 2.48% of one core, RSS 112 MB. With no request for 30 s the collector pauses and uses no CPU until the
  next request.
- **Against SPEC-deck's budgets (2% of one core, 150 MB, for 8 teams):** memory is inside; CPU is 0.48 points over,
  with 10 teams instead of 8. The terminal deck's no-motion record above was 2.28% (1.85% before the merge).
  `--interval 30` collects 15 times less often (not measured). **Recorded, not gated** (SPEC-deck-motion "Budgets"; R-17 as amended,
  Designer RULING #1517).
- **Not measured:** an hour-long run; motion on against off (motion is CSS in the tab, so the server does the same work
  either way).

Scripts and outputs: `/tmp/deck-web-measure/` (`run.sh`, `measure_server.py`, `render_live.mjs`; screenshot
`live4.png`, which fits 1440x900).

## deck-web scroll and columns: the browser deck on the live fleet, before and after D477 (2026-11-14)

Tree: branch d477 at 84b2564 (base a206780), run by the D477 request lead on port 8777 (closed afterwards), read only.
One headless Chromium tab (Playwright's chrome-headless-shell), the scripts `shot.sh` and `proof.mjs`, and the
outputs (`before-report.json`, `after-report.json`, screenshots at 1904x1948, 1440x900, 1150x900 and 1000x900) are in
`team-codeteam/design/Orc-Codeteam/scratchpad/maint-d477/scratchpad/d477/`.

| Check | Before | After |
|---|---|---|
| Left column scrollTop after a 700px wheel | 0 (no scrolling) | 700 |
| The same after 4 refreshes | – | 700 |
| Wheel over the right column | 0 | 300, left column unchanged |
| j pressed 70 times: steps with the selected row off screen | 2 | 0 |
| Distinct right edges of age, bar, %, $ per team box (all four sizes) | 2 or 3 (moot 3) | 1 in every box |
| Agents description at 1904x1948 | 150px fixed; 865 of 952 cut; 561px empty at the right | 473px; 0 cut; 2px at the right |
| Agents description at 1440x900 | 150px | 282px |
| Agents description at 1150x900 (562px panel) | 150px | 164px |

Not shown by the headless shell: the thin palette scrollbar (it hides scrollbars). Longest agents badge: 133.4px
("waits on finished child"), inside the 140px tags cell.

## deck-web wide panels: focus and BUILDS before and after D487 (2026-11-14)

Tree: branch d487 (base d6cdaae), run by the D487 request lead on port 8777 (closed afterwards), read only. One
headless Chromium page per size (Playwright's chrome-headless-shell); the scripts `shot.sh` and `proof.mjs` and the
outputs (`before-report.json`, `after-report.json`, screenshots `before-` and `after-` at 1904x1948 and 1440x900) are
in `team-codeteam/design/Orc-Codeteam/scratchpad/maint-d487/scratchpad/d487/`. The build queue was empty at both runs,
so `proof.mjs` grafted a queue shaped like Bob's 20:24 shot (3 running, 18 queued, three waits rows) into the live
snapshot; every other panel is the live fleet. Blank width is the box's inner width less the right edge of its
rightmost drawn content.

| Check | Before | After |
|---|---|---|
| Middle column width, 1904x1948 / 1440x900 | 939px / 707px | the same |
| Focus height (1904 and 1440) | 162px | 162px |
| Focus blank width at the right, 1904 / 1440 | 526px / 294px | 0px / 0px (4 tools and 4 messages beside) |
| BUILDS height, 1904 | 502px (28 rows) | 332px (left 10 rows, queued list 18 rows beside) |
| BUILDS blank width at the right, 1904 | 545px | 139px |
| BUILDS at 1440 (707px column, under the 820px threshold) | 502px, 313px blank | unchanged, one column |
| DISK at 1904 | 1131px, starts below BUILDS | 1131px, starts 170px higher |

## D489 atime: reads update atime on the data volume (2026-11-14)

Why it matters: the D489 prune keeps an old cargo copy whose atime is under a day old, so atime has to show use.

- `mount` shows `/System/Volumes/Data` as `apfs, local, journaled, nobrowse, protect, root data`: no `noatime`.
- At 22:34:08 a stat-only scan of `/Users/bob/devlop/team-tessera/land/itest/target/debug/deps` (nothing read):

| Entries | atime more than an hour after mtime | atime within the last day |
|---|---|---|
| 4228 | 1428 | 1848 |

Reads update atime on this volume, so the prune's atime test sees use. Record:
`team-codeteam/design/Orc-Codeteam/scratchpad/maint-d489-logs/atime-measure.log`.

## D491 Stage 2 reach (b): before and after (2026-11-14)

Method: `team-codeteam/design/Orc-Codeteam/scratchpad/d491-measure/measure.py <team> <n> <clone>`, output in
`tables.md`, `tessera.out` and `moot.out` beside it. Old code is 835e0fb (which already has D486), new code is 2413e6a.
Each team's last landed work orders are read from `land/wo/*.landed.json`, and a read-only shared clone is checked out
at each work order's tip. Steps are the own zone's unit steps plus the reached zones' integration steps. "ran s" is
the sum of `step_run_seconds` over each landed record's Stage 2 test rows; "no longer run" counts the rows whose step
the new code does not run. Tessera's "ran" includes its lockf wait.

Tessera:

| work order | files | zones old | steps old | zones new | steps new | test rows recorded | ran s recorded | ran s no longer run |
|---|---|---|---|---|---|---|---|---|
| lock-graph-is-test-code+set | 11 | 7 | 55 | 7 | 54 | 55 | 1000 | 10 |
| lock-tool-status-fork-lines+set | 18 | 5 | 45 | 1 | 5 | 55 | 974 | 909 |
| agent-aed2e7d934920b196 | 110 | 5 | 37 | 5 | 10 | 40 | 691 | 379 |
| agent-aec799ec330415628 | 136 | 6 | 52 | 6 | 26 | 52 | 120753 | 83985 |
| agent-acbaf176ecd6cf545 | 106 | 5 | 37 | 5 | 10 | 37 | 55011 | 41301 |
| resolve-csproj-rit | 286 | 7 | 44 | 7 | 25 | 44 | 80121 | 17664 |
| agent-a22316360dcd41823 | 8 | 6 | 36 | 6 | 30 | 36 | 20437 | 3101 |
| agent-ac10a7703fc5d68d5 | 16 | 1 | 18 | 1 | 2 | 18 | 2416 | 2128 |

Moot:

| work order | files | zones old | steps old | zones new | steps new | test rows recorded | ran s recorded | ran s no longer run |
|---|---|---|---|---|---|---|---|---|
| agent-a824677230125f52e | 36 | 12 | 12 | 12 | 19 | 12 | 1187 | 131 |
| gate1-retarget-orc-lines | 2 | 4 | 3 | 4 | 2 | 3 | 74 | 65 |
| agent-a9358774e0b3904d9 | 10 | 10 | 10 | 10 | 9 | 10 | 946 | 98 |
| vaultkit-spec-s1-clock+set | 14 | 12 | 14 | 12 | 13 | 14 | 1459 | 138 |
| agent-afa0fcce8707081b9 | 7 | 41 | 40 | 41 | 72 | 40 | 2272 | 0 |
| agent-a7e16a8e57ebda27b | 8 | 4 | 4 | 4 | 6 | 3 | 80 | 0 |
| agent-aee246dbef94ef2dc | 3 | 7 | 7 | 7 | 6 | 7 | 617 | 76 |
| mgr-spec-dashboard-parts+set | 34 | 5 | 5 | 5 | 6 | 5 | 269 | 125 |

## Agent view walk-back keys, live (2026-11-22)

Work order live-check-view-keys (loop). The model checked is deliver-behind-agent-view (wo agent-ae5b1918c6c17a158,
tip f5d1a708): `screen/view_key.py` picks the key, `scheduler/runtime_leave_view.py` sends one key a tick, and
`scheduler/runtime_screen_hold.py` sends `esc` when the keyboard is in the agent list, no view is shown and its caller
passes `esc_ok`. Its docstring and comment say what each key does is modelled, not checked live.

Setup: a throwaway herdr server, session `bilby-lvk`, started with every CODETEAM_*, CLAUDE* and HERDR_* variable
unset, so it shared nothing with the live `codeteam` session; one workspace in the scratch folder /tmp/bilby-lvk/proj.
Claude Code 2.1.328 (`claude --model haiku`, vim mode on, as Bob's sessions run) was started in its one pane with
`herdr agent start`. Main was told to start one background subagent (general-purpose, `sleep 900`) and end its turn.
herdr then showed main `idle`, and the agent list below the input box showed `⏺ main` and `◯ general-purpose  waiting
on 1 shell`. Keys went in with `herdr agent send-keys <agent> <key>` (what `Herdr.agent_send_keys` runs). Each screen
was read the way the loop reads it (`agent read --source visible --lines 40 --format ansi`, `Herdr.agent_screen`),
and each capture was given to the readers in the worktree under review: `agent_view`, `task_list_focused`, `draft`
and `view_key`. The captures are in /tmp/bilby-lvk/caps.

Start state: the pane shows the subagent's view, and the keyboard is in its empty input box. Reached by
down, down, down, enter, esc from main's view.

```
❯ Message @general-purpose…                       (faint placeholder)
  -- INSERT -- ⏵⏵ auto mode on · 1 shell · ← 23 agents
  ◯ main
  ⏺ general-purpose  waiting on 1 shell · …
```
Readers: view `general-purpose`, list focused no, draft `''`, view_key `down`.

Walk 1, the empty box with a footer pill showing (`1 shell`):

| Key (from view_key) | Screen after | Box text | Readers after |
|---|---|---|---|
| `down` | `1 shell` in the footer shown in inverse video (selected); the `← 23 agents` hint gone; list rows unchanged, no `❯` row | unchanged (placeholder) | view `general-purpose`, list no, draft `''`, view_key `down` |
| `down` | `❯ ◯ main` selected; footer `↑/↓ to select · enter to view` | unchanged | view `general-purpose`, list yes, draft `''`, view_key `enter` |
| `enter` | main's conversation back (`❯ ` empty box, `⏺ main`); the list keeps the keyboard: `❯ ⏺ main`, footer `↑/↓ to select` | empty | view None, list yes, draft `''` (screen_hold: `esc`) |
| `esc` | `  ⏺ main` with no `❯` row; footer back to `⏵⏵ auto mode on · 1 shell · ← 23 agents` | empty | view None, list no, draft `''`: nothing held |

Walk 2, the keyboard left in the list on the subagent's row (a view opened by enter, with no esc after):

| Key | Screen after | Box text | Readers after |
|---|---|---|---|
| (start) | `❯ Message @general-purpose…`, `  ◯ main`, `❯ ⏺ general-purpose`, footer `↑/↓ to select` | placeholder | view `general-purpose`, list yes, view_key `up` |
| `up` | `❯ ◯ main` selected; the view is still the subagent's | unchanged | view `general-purpose`, list yes, view_key `enter` |
| `enter` | main's conversation; `❯ ⏺ main`, list still has the keyboard | empty | view None, list yes (screen_hold: `esc`) |
| `esc` | `  ⏺ main`, no `❯` row, the footer hint back | empty | nothing held |

Typing after the walk: `herdr pane send-text` of `lvk typing probe` showed `❯ lvk typing probe` in main's box (draft
read it, view None). After ctrl+u cleared it, `herdr agent prompt` with `Reply with exactly: lvk-main-ok` was answered
by main (`⏺ lvk-main-ok`). The subagent's view was not shown again.

A read taken straight after a key can show the frame from before it: one capture taken right after
down, down, down, enter, sent back to back, still showed main's view, and the next read showed the subagent's view.
The loop sends one key a tick and reads again before the next key, so it is not affected.

Verdict: the keys end where the model says, with one step it does not model.
- Down in an empty box never changed the box text, and `draft` read `''` after every key, so the loop never held
  the session for "typing".
- enter on `main` brought main's conversation back, and the list kept the keyboard there (`❯ ⏺ main`), as
  `runtime_screen_hold`'s comment says AgentListPane models it. esc gave the keyboard back to the box, and typed
  text and a prompt then reached main.
- up from a subagent's row moved the selection one row toward `main`.
- **Differs:** while the footer shows a pill (here `1 shell`, the subagent's running shell), the first down from
  the box selects that pill, not the agent list. No reader sees the selected pill, so `view_key` says `down` again
  on the next tick. The second down enters the list at `main`, its top row, not at the shown subagent's row. The
  walk still reaches main, in four keys over four ticks (down, down, enter, esc) instead of three. Down with no
  pill showing was not tried.
- `view_key`'s docstring ("down" enters the list) and `runtime_screen_hold`'s comment ("not checked live") are
  out of date after this run. That is for the deliver-behind-agent-view order to fix: this order reports it
  and changes no code.

Cleanup: the scratch subagent's `sleep 900` outlived `herdr server stop` (its parent shell was re-parented to
launchd). It was killed by PID, and `herdr session delete bilby-lvk` removed the session. `herdr session list` then
showed no `bilby-lvk`, and `pgrep -fl bilby-lvk` found nothing. No live team, session or server was touched. The
scratch folder /tmp/bilby-lvk (helper scripts and captures) and the scratch Claude transcript under
~/.claude/projects/-private-tmp-bilby-lvk-proj are left as evidence.

## herdr pane process-info and the process start time, live (2026-11-28)

Work order kill-by-identity (loop). What it checks: herdr/herdr_agent_identity.py reads the shape herdr really
returns, and herdr/process_birth.py's offsets read the right field.

Setup: an isolated herdr 0.9.5 server with its own HOME under /tmp/kbi-probe, session `kbi-scratch`; never a live
team. One workspace was created and `sleep 300` was run in its pane.

`herdr pane process-info --pane w1:p1` returned:

```
{"id":"cli:pane:process_info","result":{"process_info":{"foreground_process_group_id":41663,"foreground_processes":[{"argv":["sleep","300"],"argv0":"sleep","cmdline":"sleep 300","cwd":"/private/tmp","name":"sleep","pid":41663}],"pane_id":"w1:p1","shell_pid":41086},"type":"pane_process_info"}}
```

`herdr agent get` and `herdr pane get` carry no pid.

The start time: libproc's proc_pidinfo(PROC_PIDTBSDINFO) through ctypes gave the test process's start as
1795887656.769301, the same second `ps -o lstart` showed. A gone pid gave ESRCH (3) and pid 1 (root's) gave EPERM (1);
both read as no token.

Verdict: the identity reader and the start-time reader match what herdr and the kernel return.

Cleanup: the server was stopped, and `pgrep` found no probe process left.

## Seat end to end on a real hc (2026-12-22)

Work order seat-end-to-end-test (loop), SPEC herdr-core §11.4. `v2/tests/integration/test_scheduler_seat_end_to_end.py`
starts a throwaway team's orc seat from its real launch script in a scratch hc (own HC_SESSION, scratch XDG), with
CODETEAM_CLAUDE_BIN set to shared's stand-in (`lib/dan/contracts/program/status_agent.py`). It checks the five labels,
the first turn end from events, one multi-line mail delivered through the terminals transport with the exact prompt
text, that turn's end from events, the delivered mark, and /exit giving a finished event with exit code 0. Every wait
is bounded and named.

Verdict: 1 passed in 3.83s (make zone-test-one, GROUP=integration). The multi-line prompt arrived byte for byte.

## Team memory commands (2026-12-24)

`v2/tests/integration/test_team_memory_verbs.py` checked the four commands against a file store, including reading
another seat's handoff and naming the decider with `--by`. `v2/tests/integration/test_team_memory_first_pick.py`
ran `handoff` before and after simulating a moot plugin install or removal in a scratch home. The team kept its first
choice of store in both cases. A stand-in refused network calls; the test did not contact a live moot server.

Verdict: 3 passed for the commands and 2 passed for the first choice of store (memory-verbs-access, 9a8979d60).

## The HerdrApp contract against the real app (2026-12-28)

SPEC herdr-core §16.6 item 2, work order herdr-app-contract-real (loop), on develop f619040e2. herdr-app 0.1.21,
hc 0.1.23. The contract suite (`lib/dan/contracts/integration/test_herdr_app.py`) does not yet take real ids, so each
row's calls ran by hand against `HerdrAppCommand(ProcAdapter())`. The scratch team was `hcr`, with its own
HC_SESSION, its own Herdr window and its own app home; no live team was touched. The rows used the ids the app held
after `up`: space `hcr` and tab `hcr.Orc`. The unknown-id rows used `hcr-unknown` and `hcr.Orc-unknown`.

The row results below read against the designer's decision herdr-app-contract-real: a failure row checks the error's
type, not its text. A rename that raises is not confirmed, and naming it again is safe. The app-error rows run against
the fake only.

| Rows | What the real app did | Result |
|---|---|---|
| available: installed, missing, window-error (3) | True, False, True | PASS |
| available: hung (1) | True while the window was stopped: `herdr-app commands` does not reach the window, and available() promises only that the app is installed (designer decision herdr-app-available) | PASS |
| name_space, name_tab on known ids (6) | the named item and only it renamed; the last name wins; `true` kept as text | PASS |
| name_space, name_tab on unknown ids (2) | HerdrAppUnknown `no space "<id>"` / `no tab "<id>"`; nothing renamed | PASS |
| failure: missing binary (2) | HerdrAppError; nothing renamed | PASS |
| failure: no window (2) | HerdrAppError, not HerdrAppUnknown (text `herdr-app: no Herdr window at ...`); nothing renamed | PASS by type |
| failure: hung window (2) | HerdrAppError `the window hung up` after 10 s; the rename landed when the window resumed | PASS as not confirmed |
| available, failure: app error (3) | the real app cannot be made to answer `{"error": "window unavailable"}` | fake only |

Verdict: of 21 rows, 18 ran and all 18 hold against the contract as decided, and 3 are fake only. An empty tab name is
accepted by the real app, which shows the tab's index.

## Hung-window naming recovery and the real-id contract run (2026-12-28)

Scratch team `hcr` (own core dan-hcr, own Herdr window and app home), code at develop ccb463328.
- Recovery: with the loop running, the window was SIGSTOPped and Kong started, opening tab `hcr.Staff`.
  The loop's `tab.rename` timed out 3 times (about 10 s each, starting 13:51:54). SIGCONT came 26 s after the
  first failure, inside HERDR_NAME_DEADLINE_S (60 s). The window refused the 4 queued renames
  (`no tab "hcr.Staff"`, the tab was not there yet). The next loop tick named it "Staff" (13:52:33).
  Nothing was restarted, and the loop wrote no give-up line. Verdict: recovers. Tab only; the space was already named.
- Contract suite with real ids (HERDR_APP_REAL_IDS=hcr,hcr.Orc, scratch HERDR_APP_HOME, ZONE_TEST_KEY_VARS naming
  both, through `make zone-test-one` run by the zone-tool at wo/loop/herdr-real-window-suite/bin/zone-tool, commit
  ab592874e, with CODETEAM_HOME and MAKEFILES pointing at the same folder): job 20261228-144923-e3d81a, 48 passed,
  6 skipped. The real leg had 18 rows: 12 ran and passed (available installed and missing; name_space and name_tab, 4
  rows each, the unknown-id rows included; failure on a missing app for both methods). 6 were skipped on purpose:
  app-error, window-error and hung for both methods, which the real app cannot produce on demand. The finalizer put
  the space and tab names back. Verdict: the HerdrApp contract holds on the real app.

## §16.7 operational trial (2026-12-28 15:34-16:05)

Run once in the loop lane, on an isolated copy, dan2x-operational-trial-team (12 of the live team's 15 seats), on Dan 2.x at 5c6148f04 (the revision read from the running processes).
- `ccdan init` (bin/codeteam init) carried 11 1.x handoffs into ledger/handoffs, and the 1.x files were moved aside.
- up, a Kong restart, down, up --resume, two halts and unhalt all worked.
- The team showed in its own named Herdr space and tabs.
- One doc-only loop change went from request through join, squash, Kong's approval and Nagatha's land to develop at 8d44f538d.

The trial was not clean:
- Every first-turn handoff read failed until a memory policy was installed mid-run (F1).
- The launcher failure (F2) and the lost first-prompt mail (F3) each needed a manual recycle.
- Every restart stopped at the --add-dir trust prompt (F4).
- Two seats looked at 1.x files, both only after their handoff reads failed.
- halt's zone-clean failed (F7), and so did zit loop (F8).

It should run again once F1-F4 land. The full report is in the loop lane's ledger, not in the repository.
