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
