# SPEC: Dan 2.x on herdr-core

- **Status:** accepted for step 1 (the terminals port), step 2 (one seat end to end, §11), step 3 (team memory,
  §10), step 4 (the scheduler on events, §13) and the two items of §12 (seat tabs, timed wakes). The other steps up to 10 are the plan; each is specified in
  full here before it is ordered.
- **Date:** 2026-12-17
- **Who decided:** Bob, 2026-12-17, through creator (dan-2x #4, #14): the Herdr app and helpers in other harnesses are
  part of 2.0, Dan 2.x has a week or two, and the done list in §8 is good for now. Folded from the draft
  `~/dev_docs/code-chi.ai/work/DRAFT-SPEC-dan-2x-herdr-core-2026-12-17.md` (ADR 2001). 2.x's ADRs are numbered
  from 2001, apart from 1.x's, so a 1.x hotfix merged into `develop-2.x` never brings a second file under one number.

## 1. What Dan 2.x is

Dan 2.x is Dan with its agents running in herdr-core (`hc`), not in Herdr TUI and tmux. The process does not change:
branch flow v5.5, the gates, the seats, Wuji, Jin and Tao stay as they are in 1.x. What changes is how Dan starts an
agent, learns its state, delivers its mail and stops it.

The purpose (Bob, 2026-12-15): a stable Python Dan that is clean, structured and easy to patch, good enough to stay a
real option after Duàn exists. herdr-core serves that by retiring Dan code, not by adding features.

2.x is built on `develop-2.x` in `~/devlop/dan-2x` and published to `candidate`. Dan 1.x stays in production on `main`
and takes hotfixes until 2.x replaces it in one step (§8).

What 2.x does not change: no gate, no Jin call and no Wuji call. A fault found in those is a 1.x fault: it goes to
creator (Dan-Creator for Dan 1.x), is fixed on 1.x, and comes to 2.x as a merged hotfix.

## 2. What was checked on this Mac (2026-12-17)

- `hc` 0.1.23 is installed beside Herdr TUI 0.9.5. The two share nothing.
- Claude Code 2.1.328 reports its status to hc: started with `hc run --bg`, `hc get` showed
  `status: {app: claude-code, state: idle}`.
- Codex 0.163.0 reports its status too (`app: codex, state: idle`). Codex must be started with `--no-daemon`.
- The API is a published schema (`hc schema`, OpenRPC, 49 methods) over a local socket, JSON-RPC 2.0, one message per
  line. `hello` reports the protocol generation (1) and the method list; `server.status` reports the core's version.
  The project's rule is that the API only grows: a test in its repository fails on any change that would break a
  client of the last release. It is marked preview, version 0.x.
- A status record carries `state` (idle, working, done, blocked or error) and, when blocked, `kind` (permission,
  question or auth) when the program says.

A real turn, seen by hand by Dan2x-Creator at 06:20 on 2026-12-17: Claude Code 2.1.328 under hc 0.1.23, in its own
`HC_SESSION`, read from hc events (dan-2x #33). This is a one-time observation, not a test: no test the team's check runs
starts a model or reads an API token (dan-2x #30).

- A turn goes status `working`, then status `done`, then a turn event `{turn: n, state: done}`. The status comes
  before the turn event.
- While working, a status can carry `msg` (seen: `Creating empty probe file`).
- An API failure gives status `error` with `msg` (seen: `API Error: 400 unknown provider for model ...`) and a turn
  event with state `error`.
- Plain `claude` with no login gives status `blocked` with kind `auth` and msg `Login reached its time limit`. Team
  seats start through `claude-home`, which has the login.
- `terminal.send` answered `{started: true, status: done, turn: 1}`.

A seat started through its launch script, seen once by the seat-pieces lead on 2026-12-20 (§11.5): `bash`, then
`claude-home`, with no `CODETEAM_CLAUDE_BIN`, in a scratch `HC_SESSION`.

- Claude Code reports its status to hc when the launch script's `bash` starts it.
- In a folder Claude has not seen, the seat opens on status `blocked`, kind `permission`, msg `trust this folder`. After
  Enter the status goes null, then `idle`.
- A turn goes `working` (with a progress value), then `done`, then a turn event `{turn: 1, state: done}`.
- `/exit` sent by `terminal.send` answers `{started: false, status: done, turn: 1}`. About 0.5 s later a `finished`
  event comes with `exit_code` 0, `reason` `exited` and `signal` null. No dialog is shown.
- The hc server passes its caller's environment to the seat (`CLAUDE_CODE_CHILD_SESSION` and the caller's task list),
  so the hc server that starts a team's seats needs a clean environment (step 5).

A seat seen once by loop's step 4 lead on 2026-12-26 (§13.6), on hc 0.1.23 in a scratch `HC_SESSION`. The seat was
started by `start_seat` from an unchanged launch script, under a clean environment (Orc #11039, loop m4-observation).

- With the task list focused and no view open, `send` reached the main conversation and started a turn there.
  Afterwards the keyboard was back in the input box.
- With a subagent's view open, `send` reached the subagent, not main. hc still answered `started: true` and sent a
  `turn` event, because main took a notification turn ("was resumed by the user"). So neither `started: true` nor a
  `turn` event shows that main got the text.
- While a background shell or subagent runs, Claude Code reports status `working` with msg `1 shell still running`,
  even when its own turn has ended and it sits at an empty input box. No `turn` event comes until a later turn.
- A status carries a `records` map with one entry per running helper (id, state, title). No entry names the view
  shown.
- `/exit` with background work running shows a "Background work is running" dialog with three options. No event comes
  while it stands. Option 1 gives status null, then `finished` with `exit_code` 0, `reason` `exited` and `signal`
  null.
- In a folder under a team's tree, Claude first asks whether to allow external CLAUDE.md imports.
- No API retry wait came up.

A real seat halted once by loop's step 5 lead on 2026-12-27 (§15.8), on hc 0.1.23 and Claude Code 2.1.328, in a
scratch session, with a background shell running.

- `halt --wait 30` sent `/exit`, read the screen at once and every 5 seconds, found the "Background work is
  running" dialog 5 seconds in, and sent the key `1`. The digit alone chose and confirmed "Exit and stop tasks":
  no Enter or Esc was needed, and the next read was empty.
- hc then sent status null, a `turn` event with state null, and `finished` with `exit_code` 0, `reason`
  `exited`. The shell ended with the seat. The stop stayed `asked`; no kill was needed.
- `Terminals.interrupt` sent while the dialog stood closed it the way Esc does: the seat stayed at its input box
  with its shell running, no turn stopped and no event came. hc answered `still_working`, after about 10 seconds.

Not yet seen: Codex in a real turn; behaviour with a team's number of agents; Antigravity.

## 3. What herdr-core gives Dan

| Dan needs | 1.x | 2.x on hc |
|---|---|---|
| Start an agent | a herdr workspace, tab and pane, then the launch line typed into it | `terminal.run` with a name, folder, labels and the first task |
| Know its state | read the screen and the transcript | `status` events: idle, working, done, blocked, error; `turn` events when a turn ends |
| Know it ended | pane and process checks | `finished` and `lost` events with the exit code |
| Deliver mail | type into the pane after checking nobody is typing | `terminal.send`, which waits for a person's unfinished draft |
| Wait for a turn | poll | `terminal.wait` |
| Stop a turn | send Esc | `terminal.interrupt` |
| Read output | `agent read` | `terminal.read` |
| Answer a prompt | send keys | `terminal.keys` |
| Another machine | `codeteam-stop`, `-move`, `-start` over SSH | `machine.add`, then the same calls with the machine's name |
| Bob takes over | the TUI | `hc attach <name>`, or the Herdr app |

## 4. What Dan keeps doing itself

- **Restart after a reboot or a core crash.** hc brings back a shell, not the agent. Dan restarts the seat and resumes
  its conversation, as in 1.x.
- **Permission prompts.** `blocked` says an agent is waiting. Dan still decides and presses the keys.
- **Mail.** The mail store, routing, holds and the record of what was delivered are Dan's. hc only carries the text.
- **Walls for harnesses other than Claude Code.** A Codex seat runs the zone guard through the team plugin's hook map,
  with the changed-paths check before a join behind it (§17.5, §17.8). An Antigravity agent's diff is checked against
  the walls at the gate.
- **Limits.** How many agents and helpers run at once.
- **Transcript reading** for tokens, models and cost.

## 5. How Dan uses hc

- **One adapter on the socket.** Dan talks to hc through its socket API in one adapter, never by running `hc` once per
  call: events need a connection that stays open.
- **One path.** No fallback to the TUI in 2.x. Two runners is the double path that made 1.x hard to patch.
- **A version floor.** Dan records the hc version it was proven against, 0.1.23, and protocol generation 1. At
  connect it reads the version from `server.status` and the generation from `hello`, and refuses an older core or
  another generation, naming the update command.
- **Labels.** Every terminal Dan starts carries `dan.team`, `dan.zone` and `dan.seat`, so `hc ls` and the Herdr app
  show who it is. For the Herdr app it also carries `herdr.space` (one per team) and `herdr.tab` (the seat's tab, by
  the rule in §12.1). The app shows a terminal with those labels in that space and tab, and makes a space or tab for an id it does
  not know (`~/devlop/3rdParty/herdr-app/defaults/AGENTS.md`, lines 146 to 156). Naming a space is an app command
  (`herdr-app do space.rename`) and is optional. This is read from the app's guide and not yet seen in a running app;
  step 6 proves it.
- **Never the running core.** A test that starts hc uses its own `HC_SESSION` and scratch XDG folders. Nothing in
  2.x's build or tests stops, restarts or writes to the core already running on the machine.

## 6. Order of work

Each step is ordered on its own, after the one before it lands. The two items of §12 are not tied to hc: each is
ordered on its own once step 1 has landed, beside step 2.

**The switch from 1.x** (Bob, 2026-12-28, question `replacement-order`, option A; ADR 2067). Teams switch from Dan
1.x to 2.x when all four of these hold, and not before:
1. **Team lifecycle and recovery:** step 5 is done (§15.9), and the decided items of §15.10 have landed.
2. **Bob's Herdr workspace and tabs:** step 6 is done (§16.6).
3. **A 30-minute operational trial passes** (§16.7). It also proves that each seat's handoff carries over and that
   nothing reads a 1.x file afterwards.
4. **Candidate qualification and publication:** step 10 is done, so the switch is to a published `candidate`.

Steps 7, 8 and 9 (machines, helpers in other harnesses, and deleting the rest of herdr and tmux) come after the
switch and are not part of it. The Herdr view, step 6, is next, and the readiness fixes for criteria 1 and 4 go on
beside it. Orc reports readiness against these four criteria. Nothing switches until all four hold.

Runtime's session ports open the loop's panes client through `codeteam2.program.open_panes`.
That client answers the whole Panes port, including `agent_identity`, while the panes port remains.

1. **The terminals port.** Beside the existing panes port, and touching nothing else:
   - a port `lib/dan/ports/terminals.py` with the calls of §3: run, list and get, label, send, wait, interrupt, read,
     keys, kill and remove, and a stream of status, turn, finished and lost events;
   - an adapter `lib/dan/adapters/terminals.py` that speaks hc's socket API (§5), with the version floor;
   - a fake `lib/dan/fakes/terminals.py`;
   - one contract suite `lib/dan/contracts/test_terminals.py` that runs against both the fake and a real `hc` started
     under its own `HC_SESSION` and scratch XDG folders, with one line per contract in `CONDITIONS.md`.

   **Done:** all four are on `develop-2.x`, and the contract suite passes against the fake and against a real hc. On
   the real hc, a small script that reports its status (OSC 7501) shows every state (idle, working, blocked with its
   kind, done and error) and the turn events, through the port's events. No test starts a model. No caller moves to
   the port in step 1. The panes port stays until step 9.

   **Landed port:** `version`, `run`, `list`, `get`, `label`, `send`, `wait`, `interrupt`, `keys`, `read`, `kill`,
   `rm` and `events`. `list(labels, machine, finished=False)` lists live terminals only; with `finished=True` it also lists finished ones. The real core and the fake both behave this way. Every call except `version` accepts an optional machine; adding machines is not part of this
   port. `run` appends an optional task as the last argv word, and labels are plain maps. Terminal status is the
   effective status: the root record, or a blocked child record when there is no root record. hc errors are exposed
   as `TerminalError` with kind, message and hint. Two kinds are the adapter's own, for a failure that never reached
   hc's reply, and stay separate (Orc #8910): `core_unreachable` when the socket cannot be reached or drops (no core
   is listening, or it stopped), and `bad_reply` when a line from the core is not JSON. A caller can tell an outage,
   which ends when the core is back, from a fault in the core or the adapter, which does not.

   `SocketTerminals` uses newline-delimited JSON-RPC over the supplied Unix socket; it does not start hc. On first
   use it reads `hello` and `server.status` and refuses an unsupported core with kind `unsupported_core` and an
   `hc update` hint. `events` subscribes when called on its own connection, skips heartbeats and ends after the
   requested idle period without a matching event. The contract suite exercises the fake and a private hc; its status
   agent reports OSC 7501 states without starting a model.
2. **One seat end to end** (creator, 2026-12-17, dan-2x #275, #278): start one seat through the port, deliver one
   message, see its turn end from events, stop it, as §11 says. **Done:** §11.6.
3. **Team memory** (creator, 2026-12-17, dan-2x #203): the port, its two adapters, the fake, the contract suite and
   the verbs of §10, with §10.5's readers moved onto the port. It comes before the scheduler moves to events because
   steps 4 and 5 rewrite idle clear and the launch script, which read and write the handoff. With the port in first,
   they change once. **Done:** §10.7.
4. **The scheduler on events.** State comes from hc events. Each screen reader is deleted as its last caller goes.
   The plan is §13. **Done:** §13.9.
5. **Start, stop, halt and restart** of a whole team on hc, with Dan's own restart after a reboot.
   The plan is §15. **Done:** §15.9.
6. **Bob's view: the Herdr app** (Bob, 2026-12-17). Dan lays out a space per team, and the tabs of §12.1, through
   the labels in §5. The plan is §16. **Done:** §16.6. Next after step 5 (Bob, 2026-12-28).
7. **Machines** (after the switch). omega as an hc machine; a team moved with no scripts.
8. **Helpers in other harnesses** (Bob, 2026-12-17: inside 2.0; after the switch, Bob 2026-12-28). A lead starts a helper in its own terminal with hc,
   in Claude Code, Codex or another harness, gives it a task and gets its report back as a message. Dan supplies:
   - the roles as hc templates, generated from the agent catalog;
   - the walls: a helper outside Claude Code has its diff checked against the zone's walls at the gate;
   - the limits: how many helpers a lead and a machine may run, counted by Dan;
   - the cost: each helper's tokens read from its own harness and added to the request's total;
   - the hand-back: a helper's report is checked for its required parts before the lead acts on it.
9. **Delete what is left of herdr and tmux.** One path only. After the switch (Bob, 2026-12-28).
10. **Docs, then publish to `candidate`.** Before the switch: the switch is to a qualified, published candidate.

## 7. What is retired

Each item is confirmed by its lane before it is deleted, in step 4, 5, 7 or 9. Sizes are from `develop-2.x` at
`5546ae0f1`.

- `lib/dan/adapters/panes.py` and its port (36 calls over herdr and tmux, 334 lines): replaced by the terminals port.
- `v2/codeteam2/herdr/` (starting and checking the herdr server).
- Most of `lib/dan/screen/` (19 files, 375 lines): reading a draft from the input box, the API retry line, the API
  error line, insert mode, which agent view a pane shows, the task-list focus. The permission prompt reader stays
  until the blocked state is shown to be enough.
- In `lib/dan/scheduler/` (100 files, 3,989 lines), the parts that exist only to drive panes: making and finding
  panes, tabs and workspaces, the typing and identity refusals, the screen holds, own-paste repair, leaving a
  subagent's view, closing exited panes, and the API retry and stall watchers where status events cover them.
- The team move scripts (`codeteam-stop`, `codeteam-move`, `codeteam-start`) where hc machines cover them.

About 180 files outside tests mention herdr or tmux. Not all of them go; the lanes sort them.

## 8. Done

Dan 2.0 is done when all of these hold on this Mac (Bob, 2026-12-17: good for now):

1. A team runs on hc from `up` to `down`, and Bob's 30-minute test passes on it: a one-file fix by Dan's own lanes,
   through the normal path, live in under 30 minutes.
2. No Dan code reads screen text to learn whether an agent is working, idle or finished.
3. No Dan code names herdr TUI or tmux.
4. A Mac reboot brings the team back with one command.
5. A team runs on omega from this Mac with no move scripts.
6. Bob can find and take over any agent in the Herdr app, laid out by Dan, and from `hc ls` and `hc attach`.
7. A lead completes a request using a helper in another harness, inside the walls, limits and cost count of §6
   step 8.
8. Every seat reaches decisions, its handoff, the milestone status and questions only through the verbs of §10, and
   the one contract suite passes on both adapters (creator, 2026-12-17, dan-2x #203).

Then the switch: `main` moves to `candidate`'s tip, each team is stopped on the TUI and started on hc, and 1.x is
frozen. Teams move one at a time, since an agent cannot be carried from the TUI to hc.

## 9. After 2.0: Jin zones by kit

2.0 keeps the four zones of `jin.toml` as they were: `bin`, `dan`, `share` and `v2` (creator, 2026-12-17, dan-2x
#84). Zones that follow the kits are the direction after 2.0: one zone per tool interface, per logic kit and per data
or pure kit, with the composition code and the test helpers in zones of their own (ADR 2002 has the map).

It waits on two changes to Jin, which Jin-Creator has taken on (creator, 2026-12-17, dan-2x #94):

- **Merge advice.** On 2.x, `cjin init` advised 23 merges, and every one rested on a use Ting bound by name only in
  one direction. Its advice also changed between runs. Both are Jin bugs, fixed after SPEC-jin §6.8.
- **Shared zones.** SPEC-jin §4.13 counts what a test is built from as inside its zone. For Python, init counts each
  import of `model` types or `fakes` stand-ins as a use of another zone. Counted that way, about 4 in 10 of Dan's
  tests would leave their kit's zone and gate only at landing. Creator would not change where tests gate because of
  how the tool counts use (dan-2x #84). Jin will let a zone be declared shared (data types, interfaces, stand-ins),
  so a test that uses a shared zone stays in its own zone.

When both have shipped, the map is tried again from the designer's report and Orc-Dan2x's three `cjin init` outputs,
which are kept as the record.

The Jin contract also follows Jin 2.0.15 for an unknown proof level: exit 4, a refusal naming the level, and a
`fault` with reason `unknown-level` and a `slower_path`. The fake returns the same tool-fault shape; the proof record's
`fault` field is optional.

## 10. Team memory

Bob, 2026-12-17, through creator (dan-2x #174, #194). Bob's part: agents act only through Dan's verbs, never on
storage; one port with two adapters, moot facts and ledger files, picked in the manifest; a fake; one contract suite
that both adapters pass; role text names only the verbs. The rest is the designer's (ADR 2004). It is step 3
of §6 (creator, dan-2x #203).

### 10.1 What it is

A team's memory is what its seats must keep across a compaction or a restart: the questions for Bob, each seat's
handoff, the decisions, and the milestone status. In 2.x an agent keeps it only through Dan's verbs. It never writes
those files or calls moot for them itself. Behind the verbs is one port with two adapters, moot or plain files in the
team's folder, and the manifest picks one.

### 10.2 The verbs

| Verb | What it does | What it replaces |
|---|---|---|
| `codeteam-question <manifest> ask`, `answered`, `withdraw`, `list`, `check` | Manages questions for Bob. Access is checked for the calling `CODETEAM_SESSION` before the store is touched: `list` and `check` need repo questions read access; `ask`, `answered` and `withdraw` need read-write. No seat or a display name alone is refused with exit 2. | Question storage moves behind the port. |
| `codeteam2 handoff <manifest>` | Writes the calling seat's handoff from standard input. `--read [<seat>]` prints a seat's handoff. | Writing `ledger/reports/handoff.md` by hand, and the handoff entry in moot's journal. |
| `codeteam2 decide <manifest> <subject> <text> [--by <who>]` | Records the decision on a subject. It replaces the decision already on that subject, which is kept as replaced. | The interim moot fact `decision <team> <subject>`. |
| `codeteam2 decisions <manifest> [<words>] [--replaced]` | Lists the decisions whose subject holds the words, newest first. `--replaced` adds the replaced ones. | Searching moot's facts. |
| `codeteam2 milestone-status <manifest> [<text>]` | With text, sets the team's milestone status, replacing it. Without text, prints the date, then ` | ` and who set it when the store keeps who, then the status text on the next line. A MOOT status has no who, so it prints the date alone. | The interim moot fact on the team's milestone status, in the shape of §10.4. |

- Each verb records who called it, from `CODETEAM_SESSION` read through `session_key` (§10.5), as `say` does. A seat writes only its own handoff.
- `decide` is the name of 1.x's interim verb. If 1.x's verb ships first, 2.x keeps its arguments. It also keeps 1.x's
  file location and line format for the files adapter, so nothing moves at the switch.
- `decisions` lists by date, newest first. Within one date, the only order it promises is along one subject: that
  subject's current decision comes before the decisions it replaced. Two subjects decided on the same date come in
  either order, because the files adapter's lines carry a date and no sequence.
- When the adapter's store does not answer, the verb fails with the reason and a non-zero exit. It never writes to the
  other store.
- **The one exception: a failed retire after the new fact is filed** (ported from 1.x 1c82774aa1; ADR 2062). `decide`
  and `milestone-status` file the new fact first and then retire the one it replaces. When that retire fails, the
  verb does not raise. It reads the fact's timeline back and prints one line per failed retirement, `retire <fact_id>: <state>`, followed by ` (<reason>)` when a reason is present:
  - `settled`: a complete read shows the old fact withdrawn or retired. Exit 0.
  - `still active`: the old fact is still live. Exit 1.
  - `unknown`: the read is incomplete, timed out or finds no record. Exit 1.

  When the retire failed because the store never answered (a network error with no status) and the read-back says
  `still active`, the verb retries the retire once. A retry that succeeds is `settled`; a retry that fails is read
  back again and reports what that read shows. There is no second retry (shared squash suummszm).

  The new fact stays filed in each case. A non-zero exit says that the old fact may still be live, and the caller
  retires it again or reports it.

### 10.3 The port

- **The port:** `lib/dan/ports/team_memory.py`, with the reads and writes behind the five verbs. It takes and returns
  plain records (a question, a handoff, a decision, a milestone status), whose types live in `lib/dan/model/`.
- **Two adapters:** `lib/dan/adapters/team_memory_files.py` and `lib/dan/adapters/team_memory_moot.py`.
- **Questions have a port of their own:** `lib/dan/ports/team_questions.py`, `TeamQuestions` (`ask`, `close`,
  `open_questions`, `used`, `stray_lines`). The moot adapter takes its questions through it. For the central scope
  it is `lib/dan/adapters/central_questions.py`, which holds nothing (§10.8.1).
- **A fake:** `lib/dan/fakes/team_memory.py`.
- **One contract suite:** `lib/dan/contracts/test_team_memory.py`. It runs against the fake and both adapters, with
  one line per contract in `CONDITIONS.md`.
  - The moot run uses a scratch estate, never a team's own. Moot's team gave the way (creator #1767, from
    Designer-Moot): a catalog record `dan-contract`, made once with `mootx01 db create dan-contract --no-encrypt`,
    and for each run a server of its own, `mootx01 serve --db dan-contract --in-memory`, on a free port of its own.
    That server holds a fresh, empty estate that goes when the process exits, so there is nothing to drop.
  - The record is never encrypted: an encrypted one saves a key in the Keychain, and no automated test saves
    anything there (moot's rule).
  - The run never posts to the team's moot address. The adapter is given the scratch server's address, and reads
    the `estate_id` from `moot_estate_status` at the start of the run.
  - **Fails closed** (#3056, #3066). The moot run goes ahead only when it can prove that its server is scratch. The
    proof is by construction, and all four parts must hold:
    - the run started the server itself, on a free port of its own;
    - the server runs with its home under the run's scratch folder, on the database `dan-contract`;
    - a check of the files the server opens shows no catalog, config, stats or estate file outside that scratch
      folder;
    - every call goes to the `estate_id` the run read from that server at the start, and a call bound to any other
      id is refused.

    An address taken from a manifest, an environment variable or a default never counts as proof. When the run
    cannot prove it, it fails; it never skips. Files runs work under the team's scratchpad, never in HOME.
  - The MOOT leg lives in `lib/dan/contracts/validation` and uses `scratch_moot`. It checks the scratch catalog,
    estate and observer location before serving, and binds adapter calls to the server's address and estate ID. The
    open-paths snapshot covers the server; the observer store line is checked over the server log at teardown.
    Before serving, the scratch MOOT also checks its `db list` and `db create` children: their environment has the
    home keys under `<root>/home` and no `MOOT*`, `*ESTATE*` or other `XDG_*` keys; their output names only paths
    starting with `<root>/` and HTTP(S) URLs; and the estate folder and another new path appear under the root.
    The children run with `<root>/home` as their working directory; a missing or unwritable scratch root fails closed.
    A failed proof prevents the server from starting. The children's opens outside the root are not observed.
- **Only the program picks the adapter,** from the manifest. No other Dan code names the files or the moot subjects.
  The one exception is the status bar's count, which always uses the files adapter (§10.5).
  The handoff key `seat/<product>/<seat key>/handoff` is a moot subject, so it lives in the moot adapter.
  The hook's `TeamPlace.pick_args()` supplies the manifest, manifest path, team home and user home to the picker; it
  does not derive or pass a separate team name.
- **Moot's wire:** building a moot `tools/call` request and reading its answer is pure code, in
  `lib/dan/adapters/moot/` (kind `pure`), as hc's decoders are in `lib/dan/adapters/hc/`. Moot's address and headers
  live there too. The post itself stays with each caller, through the `Net` port.
  - The moot adapter uses it for its own calls. Malformed replies raise `TeamMemoryError` naming the tool and the
    invalid key or field; malformed JSON-RPC envelopes also name the tool.
  - Neither copies it, and it does not go in `lib/dan/ports/`, which holds only interfaces.

### 10.4 The two adapters

The manifest chooses: `[memory] backend = "moot"` or `"files"`.

- With no key, the backend is picked once, the first time any Dan program needs the team's memory. It is moot when
  the memory plugin is installed (the test in SPEC-branch-flow-v5.5 §24.1), and files otherwise. A plugin record that
  cannot be read finds no plugin, so the pick is files.
  - The pick is written to `<team home>/ledger/memory-backend` as one word, `moot` or `files`. The file is only ever
    created, never replaced, so two programs that pick at the same moment keep one answer.
  - A file that holds anything but one of those words is not replaced either. The program refuses, naming the file,
    and a person fixes or removes it.
  - Every later pick reads that file and never tests the plugin again. A plugin installed or removed while the team
    runs changes nothing.
  - Only the program's pick names that file.
- A key, when set, always wins over the file.
- The choice holds for the whole team. Nothing switches backend on its own.
- The moot adapter's team name is the manifest's nonempty `product`, or the manifest file's stem when `product` is
  absent or empty. The program derives it when constructing the adapter; callers do not pass a separate team name.

The backend picker is built, but the §10.5 callers have not yet been wired to it. It checks the first pick under
`ledger/memory-backend.lock`; a concurrent loser reads the winner's word. A malformed plugin record also counts as
absent, and an invalid saved word raises `TeamMemoryError`. A non-table `[memory]` or a backend other than `moot` or
`files` raises `JjError` naming the manifest and the offending value.

| Record | files | moot |
|---|---|---|
| Questions | `<team home>/questions.md` and `questions-closed.md`, as today. The moot adapter uses the same files. | The same files. |
| A decision | One line in `<team home>/ledger/decisions.md`: `- <subject> \| <date> \| <who> \| <text>`. A replaced line moves to `decisions-replaced.md`, with the date it was replaced. | A fact with the subject `decision <team> <subject>`. A replaced fact is retired, naming what replaced it. |
| The milestone status | `<team home>/ledger/milestone-status.md`, replaced whole. | A fact with the subject `<team>` and the predicate `milestone status <team>`, the status text as its object, which is Dan 1.x's shape (`codeteam milestone`). The old fact is retired. |
| A seat's handoff | `<team home>/ledger/handoffs/<seat>.md`, replaced whole. | A memory at `seat/<product>/<seat key>/handoff`; idle clear passes only the seat key to the port. |

- **Who sees a handoff in moot** (Bob, 2026-12-24, via creator #5799; ADR 2031). A handoff memory sits in the
  repository's MOOT beside the decisions, so any role that can read that MOOT can find it with direct MOOT tools
  (§10.8.3, "What a direct MOOT tool sees"). Per-seat handoff privacy is deferred, and this does not hold team memory
  back from going live.
- **A decision line stays readable** (Director #6044, Orc #6048). A decision is refused, before any store is
  touched, when any field holds a line break, or its subject, date or who holds ` | `. The refusal names the field.
  The check lives in the decision type itself (`dan.model`), so both adapters refuse alike and the contract suite holds
  one behaviour. A store that already holds a bad line is repaired by hand, never rewritten by code. The line format and the records already
  written are unchanged.
- **One milestone shape for both versions** (creator #4121, Orc #4125). Dan 1.x's `codeteam milestone` already
  files the milestone status as above, so 2.x writes and reads that same fact. A reader that lists a team's records
  for a report (the Director's, the designer's) reads the milestone status through `milestone-status`, beside
  `decisions`, never through a search of decision facts alone. The moot fact does not record who set the status:
  1.x's shape has no place for it, and the files adapter keeps it.
- **Decisions keep 2.x's shape** (`decision <team> <subject>`), on purpose. 1.x files a decision under its bare
  subject, which would clash in the central store that every team shares (§10.8.1).
- **The interim facts move once.** The orchestrator's facts with the subject `milestone status <team>` are filed
  again in the shape above and then retired, so no reader has to know two shapes.

- **Questions stay in the file under both adapters.** The status bar counts them on every refresh and must always
  show that number (Bob, 2026-11-09). The count must not depend on a network call or on moot being up.
- **Each seat sees only its own questions** (creator #21979, Orc #21987, under Bob's per-role requirement). The file
  stays one shared record; only what each seat is shown changes.
  - **Owner.** A question's owner is the seat recorded as asker on its line (`- <id> | <date> <seat> | ...`). When the
    line carries an explicit `| Origin: <seat>` field, the asker is the proxy filer and the origin seat is the owner.
    Nothing else decides it: no owner is guessed from the question's prose. (No tool writes `Origin:` today; until one
    does, the owner is the recorded asker.)
    - *Origin syntax* (ADR 2087). The field is the line's last ` | `-separated segment, exactly `Origin: <seat>`.
      A line is split on ` | `; only a final segment that starts `Origin: ` is the origin field. `Origin:` text
      anywhere else, inside the problem, an option, a pick or `Detail:` path, is prose and never sets the owner.
      `--detail` writes its own `Detail: <path>` segment, so free-form detail can never be the final segment once
      an origin is written after it.
    - *Seat spelling.* `<seat>` is a seat's session name exactly as the manifest gives it (case-sensitive, e.g.
      `Orc-Dan2x`), with no surrounding text. A value that is not a seat of this team is not an owner: the line
      falls back to the recorded asker.
  - **Seat count.** A seat's status bar and its start and post-compaction context show the number of its own
    unresolved questions, through one shared pure filter over the records. A seat that owns none shows 0. The start
    and post-compaction context count landed in squash `vlsmzqyvstztznnnknpnwmlxmtrqwsro`; it is shown only when
    the seat can read questions and is recognized in the manifest.
    *Interface (shared):* `QuestionRecord.origin: str | None` holds the parsed trailing `Origin:` value.
    `seat_questions(questions, seat, *, seats: Collection[str])` returns the open questions that `seat` owns. `seats`
    is the manifest's session names, and an `origin` counts as the owner only when it is in `seats`. Otherwise the
    recorded asker owns the question (Coord-shared #22217, ADR 2087). The shared question record, line parser and
    formatter, and seat filter landed in squash `zmpuyykvxymvmvolqpttpymurltuqylt`. Closed-question parsing retains
    the origin from the question portion before its closing field.
  - **No stray-line indicator** (Orc #23267). The separate stray-line indicator of the frozen v2 design is not
    carried over: a line with no recorded owner is counted by no seat. The team-wide `codeteam-question` check
    still reports such lines.
  - **Unknown seat.** A caller whose seat cannot be identified, or that is not a seat of this team, is shown no count:
    never the team total.
  - **Team overview** stays as it is, separate from the seat count: the whole open list, for the roles that already
    read it. Its access is unchanged. `codeteam-question list` and `check` cover the team; after an ask, answer or
    withdrawal, the command reports the calling seat's own count. The status-line and command changes landed in
    squash `qsqruunlukozpyvrvosyxqmqrswsokun`.
  - **Leadership roles** (orchestrator, designer, Director) are told in their role text how to list the open
    questions, route one to its owner, and retire an answered one with `codeteam-question answered` or `withdraw`,
    within the authority they already have. No answer, hold or authority changes.
- **A closed question names who closed it.** Its line in `questions-closed.md` ends `| <date> answered by <who>:
  <answer>` or `| <date> withdrawn by <who>: <reason>`, where `<who>` is the caller's `CODETEAM_SESSION`, as for
  every verb. A caller with no `CODETEAM_SESSION` has no seat and is refused before anything is written (§10.8.3),
  so no line is ever recorded under a name the caller did not prove. A line closed before this has no `by <who>`, and
  is read with who unknown.
- **The moot subjects are the interim agent file's.** Facts filed during the interim are read as they are.
- **`<team>` in the moot subjects** is the manifest's `product` when it is set and not empty, else the manifest
  file's name without `.toml` (`lib/dan/program/team_memory.py`). dan-2x's is `dan-2x`, its `product`.
- **A files-adapter write** takes the file's lock and replaces the file whole, as `codeteam-question` does.
- **A handoff carries when it was written, to the second** (creator #3027, for idle clear through the port).
  `Handoff(seat, written_at, text)` carries the time as `YYYY-MM-DDTHH:MM:SSZ`; its `date` property gives the date.
  - The moot adapter takes the time from the memory's `filed_at`; the fake retains the caller's time.
  - The files adapter stamps its own clock and writes the handoff file's first line as UTC time. It reads only that
    form. A file whose first line is anything else, a bare date included, is a malformed handoff: the read fails and
    names the file, and no time is guessed. The seat's next handoff replaces the file whole.
  - **A fact's time is the full UTC `event_time` MOOT gives it.** When the moot adapter picks the next time on a date
    for `decide` or a milestone status (`next_fact_time`), it reads only that form. A fact on that date whose
    `event_time` has no time of day fails the write, naming the fact's subject, and no time is guessed. A store
    holding such a fact is repaired by hand, never by code.
  - Idle clear counts a seat's handoff as read back when the port returns one written at or after the moment the
    clear began. A handoff stamped in the same second as a clear that began partway through that second does not
    count. It reads only through the port, and never the transcript or a moot memory id.

### 10.5 What moves behind the port

- `bin/codeteam-question` writes through the port.
- The status bar (`bin/codeteam-statusline`) and the questions view (`lib/dan/plugin/cmd_questions.py`) read through
  it.
  - The status bar always uses the files adapter for its count, whatever the team's backend. Questions are in the
    files under both adapters (§10.4), so it counts the same store, and its count never waits on moot.
  - The status bar takes the team home folder as its one argument, and the launch script passes it. The launch script
    and the status bar ship together, so a seat started by this Dan always passes the folder.
- **Old handoffs at cutover** (ADR 2029 amendment 1). `ccdan init` carries old handoffs once as described in §15.10;
  `codeteam2 handoff --read` reads only through the port and has no old-file fallback. The old files stay where they
  are, and the zone guard still protects them (§10.8.3).
- The handoff readers read and write through it: `lib/dan/hooks/zone_guard/mode_start.py`,
  `lib/dan/team/team_write_launch_script.py`, `lib/dan/runtime/scripts.py` and idle clear
  (`lib/dan/scheduler/runtime_idle_clear.py`).
- The session-start brief and the after-compaction text (`mode_start.py`) also read the seat's open questions and the
  team's decisions through it, and name no handoff file on any backend: they point the seat at
  `codeteam2 handoff <manifest> --read`. The launch script's first prompt tells every seat to read its handoff first,
  whether or not it wrote one before.
  - The hook finds the seat through `HookPorts.team`, a `HookTeam` (`lib/dan/ports/hook_team.py`):
    `session(key, /)` returns the `dan.model.team.Session` the key names, or `None`. The loop's `Team` satisfies it.
    A `Session` also carries `home: Path | None`, the seat's home folder; it defaults to `None` and does not change `cwd`.
    The pure `seat_home(manifest, root, key, expand)` resolves the orc to `root/design/<display>`, a managed assistant
    to `root/<tier or design>/<display>`, and an external assistant to `expand(home or worktree)` as a path. Other keys
    resolve to `root/workcrews/<key>`. The last assistant entry with a matching name decides; `expand` is supplied by
    the caller and used for external assistants.
    `Session.answers(name)` matches the session's key or agent exactly, or its display name without regard to case.
    `FakeHookTeam` uses this rule on its seeded sessions and returns the first match, or `None`.
    `dan.team.team_hook.team_hook(files, manifest)` builds a lightweight `HookTeam` by reading the manifest and
    `<team root>/team/team.json` through `Files`, without opening the full runtime team or writing files. Its sessions
    comprise the orc, every `[[assistants]]` seat (external ones included) and the lanes in `team.json`; it returns
    the first matching session. Each session's `home` is the seat's home folder, using the same rule as runtime's
    `session_dir` (staff under `<tier>/<seat>`, lanes under `workcrews/<lane>`); `cwd` is unchanged. An external seat
    with no `home` or `worktree` has no seat home.
    The orc's working directory is the expanded manifest `repo` when present, otherwise the team root; assistants
    and lanes use the team root. A `team.json` that is not an object with `lanes` is refused.
    `Team.session(name)` returns the seat whose key is the name, else the first seat that answers it, in
    `team_hook`'s order: the orc, the assistants in manifest order, then the lanes. It returns `None` when no seat
    answers, and never raises. `Team.answering(name)` lists every seat that answers the name, in the same order. A
    caller that needs exactly one seat, as the memory verbs do, uses `Team.answering` and refuses when it lists more
    than one (§10.8.3, "A caller is one seat"; ADR 2038).
  - `dan.model.session_key.session_key(environ)` returns the nonempty `CODETEAM_SESSION` value, or `None` when it
    is unset or empty. It is the one reader of `CODETEAM_SESSION`: every verb, hook and brief takes the caller's
    seat from it and never reads the variable itself. `dan.manifest.seat_display.seat_display(manifest, key, lanes)` is pure, and takes every name from
    `seat_name` (SPEC v5.5 §24.3, one function): for `orc`, it returns the `orchestrator` seat's name; for a key in
    the resolved lane names it returns `<coordinator>-<key>`; otherwise it returns the key unchanged. It reads no
    `orc_name`, which §24.3 retires.
  - For the brief's seat key, the hook looks up `CODETEAM_SESSION` through `HookPorts.team.session` and uses the
    returned session's key. If the name is absent, no session matches, or the team cannot be built or read, it falls
    back to the hook's lane value.
- Role text names only the verbs. The agent catalog is creator's, so the designer asks creator for that change when
  the verbs land.

### 10.6 Not in this section

- The interim agent file also keeps `current milestone <team>`, `decision needed <team> <id>` and
  `next review <team>` in moot. Bob's five verbs do not name them, so they stay as the interim file says until he
  does.
- Moving a team's records from one adapter to the other.
- A lane's parked moot notes, `ledger/memory/pending-moot.md`. They hold the coordinator's request memories while moot
  does not answer, which are not one of the port's records (§10.4), so the start brief and the stop hook keep reading
  that file directly.

### 10.7 Done

1. The port, both adapters, the fake and the contract suite are on `develop-2.x`. The suite passes against the fake,
   the files adapter and a scratch moot estate.
2. The five verbs work on a team on each adapter. A team with no `[memory]` key keeps its first pick after the
   memory plugin is installed or removed.
3. The readers named in §10.5 go through the port. No Dan code outside the two adapters names the files or the moot
   subjects, with one exception: the handoff file layout has one pure home, `dan.model.handoff_path`.
   `handoff_path(ledger, seat)` gives `<ledger>/handoffs/<seat>.md` and refuses an empty seat, `..`, or a seat
   that holds `/`. `dan.model.handoffs_dir` gives the folder under the team home, `HANDOFFS_DIR`
   (`ledger/handoffs`), for the zone guard's check of the folder itself, and `handoff_path` builds on it (Kong via
   Orc #6087). The old file's name (`ledger/reports/handoff.md`, which the zone guard protects, §10.8.3) lives
   beside it. The files
   adapter and the zone guard's handoff check (§10.8.3) both call it, and neither writes the layout out itself. The
   status bar's use of the files adapter for its count (§10.5) is the one place a program picks an
   adapter other than from the manifest.
4. Both scopes of §10.8 pass the contract suite on the fake, the files store and a scratch MOOT.
5. The isolation tests of §10.8.5 pass on the fake, the files store and a scratch MOOT.
6. The verbs and the zone guard refuse as §10.8.3 says.

### 10.8 Two scopes: the repository's and the central

Bob confirms that Dan 2.x includes MOOT memory: one central system MOOT, plus a separate one for each repository
(creator #3033, #3147). The central scope is a MOOT only, never a files store, and never the repository's MOOT
(Bob, creator #4315, #4316). The repository scope has both stores, MOOT and files, built together with the same
operations, the same records and one contract suite. ADR 2015 and ADR 2020 record the calls. No team's records move
as part of this. The team's records stay where they are until a separate switch, and no test writes to a live store.

#### 10.8.1 The scopes

| Scope | What it holds | MOOT | Files |
|---|---|---|---|
| `repo` | The team's own memory: its decisions, its milestone status, its seats' handoffs and its questions. | The repository's own MOOT, at the address in the manifest's `[memory] repo_url` (§10.8.6). | `<team home>/ledger/`, as §10.4 has it. |
| `central` | The system's decisions and milestone statuses, shared by every team. It holds no handoffs and no questions. | The machine's central MOOT, at the `url` in `machine.toml`'s `[memory.central]` (§10.8.6). | None: the central scope has no files store. |

- **One port, one store per instance.** The program builds one `TeamMemory` for each scope a caller may use. Each
  instance is bound to one store, either one MOOT address with its `estate_id` or, for `repo` only, one root folder,
  and cannot reach another. The two scopes have separate configured addresses, and no code works one out from the
  other.
- **The same operations and records in both scopes.** The records already name the team (a decision's subject
  `decision <team> <subject>`, a milestone status's subject `<team>` and predicate `milestone status <team>`, §10.4),
  so many teams share the central MOOT without clashing. That holds only if a team name reads one way inside a
  subject, so a central team name must be nonempty, with no whitespace. Any other name is refused before the store
  is touched, naming the team.
- **Handoffs stay in the team, and only in `repo`.** A seat's handoff is its own working state, never a system
  record, so the central scope refuses `handoff`. Who in the team can read one is §10.8.2's `handoff` setting for the
  verb and the files, and §10.8.3 for direct MOOT tools.
- **Questions are only in `repo`.** They live in the repository's file (§10.4), and `codeteam-question` names no
  scope. The central store's questions hold nothing: an ask or a close there is refused, naming the central scope
  and the repository's `questions.md`, and its question reads are empty.
- **`repo` is the default.** A verb uses `central` only when the caller names it (`--scope central`). Nothing picks
  `central` on its own.
- **The backend pick.** The repository's pick is as §10.4 has it (ADR 2007). The central store is always a MOOT. Its
  address is set once for the machine, as setup, and no team picks it, because one team's pick would split a store
  that every team shares.

#### 10.8.2 Access

Bob approved these defaults as the starting configuration (creator #3864). Each role has three settings:
- **`repo`:** decisions and milestone status in `repo`, set to `none`, `read` or `read-write`;
- **`central`:** the same records in `central`, set to `none` or `read-write`;
- **`handoff`:** `none`, `own` (the seat's own handoff), or `team` (its own, and another seat's of its own team).

**Questions follow `repo`** (runtime #4230). Questions live only in the repository's file (§10.8.1), so they have
no setting of their own. `codeteam-question list` and `check` need `read`, and `ask`, `answered` and `withdraw`
need `read-write`. The status bar's count is not a verb and is never gated (§10.5).

| Role key | `repo` | `central` | `handoff` |
|---|---|---|---|
| `repo-orchestrator`, `repo-designer`, `director` | read-write | read-write | team |
| `spec-guard`, `zone-coordinator`, `request-lead`, `integration-builder`, `docs`, `docs-review` | read-write | none | own |
| `security-reviewer` | read | none | own, only when it runs as a session |
| `preflight-checker`, `test-writer`, `port-coder`, `mechanical-coder`, `test-runner`, `change-reviewer`, `spec-guard-check`, `root-cause-investigator`, `test-scout`, `test-mover`, `bakeoff-worker` | none | none | none |

- **The policy file is the authority.** These values live in the product's policy file in the agent catalog,
  `products/<product>/memory-access.toml`, with one `[memory-access.<role key>]` table per role. Creator keeps the
  file, and for dan-2x it covers the 20 catalog roles and `director`. The program finds the file as §10.8.6
  says. No access value is written in code, so a change to the file changes access with no code edit. A role the
  file does not list has none. A missing, unreadable or malformed file refuses every verb that checks access,
  naming the file, so no role reaches a store.
  - **Session-only handoff** is data in the same file: `handoff_session_only = true` on a role's table means the
    role's `handoff` holds only when it runs as a session, and as a subagent it has none. `security-reviewer` sets it.
    When the key is absent, it is false.
- **Roles are named only by their stable agent key,** the catalog's agent file name (`spec-guard`,
  `integration-builder`, `security-reviewer`). `port-coder` covers `port-coder-1..3`, and `mechanical-coder` covers
  `mechanical-coder-1..3`. `spec-guard-check` is a role of its own, with no access, whatever `spec-guard` has.
- **How a caller resolves to its role:**
  - **A seat:** `CODETEAM_SESSION`, read through `session_key`, names the seat. The seat's `[[assistants]]` entry in
    the manifest gives its agent key, and the agent key gives its row.
  - **A subagent:** its agent key is the agent type the harness reports to the zone guard's hook. Its access is
    the narrower of its own row and its seat's, on each setting.
  - The orchestrator resolves through `orc_agent`, and a lane seat through its `agent` or `lane_agent`.
  - A caller whose key cannot be found has none. Its refusal names the manifest file and the key it looked for, so
    the fix is plain.
- The pure `dan.model.memory_access` function takes role policy tables; `dan.seat.seat_memory_access` resolves the
  seat and reads the policy through the catalog and seat-role ports.
- The pure `dan.model.agent_role(agent, table)` gives the row an agent key names: the key itself when the table has
  it, else its base when the key ends in `-<number>` and the table has that base, else `None`. `verb_access` and
  `seat_memory_access` both use it.
- **One check for every verb.** Each verb asks the program's one call, `verb_access`, through the `memory_check`
  port, and no verb reads the policy or the manifest for access itself. `verb_access` returns `None` when allowed,
  otherwise a refusal string. It takes the manifest path for lookup errors, and optional target seat and agent keys;
  it refuses an unknown target or an action other than `read` or `read-write`. It checks the session,
  catalog, caller role, action, agent, grant and team before checking whether the target is a seat; only a
  granted caller of this team is told that a target is not a seat.
- **Aliases are never read for access.** A seat's display name (`[seats]`, SPEC v5.5 §24 item 3), a team's private
  persona names (the team's crew table), and the shipped names (`agents-bundle/mapping.toml`, SPEC v5.5 §24 item 2) are
  for people and mail only. Authorization never looks one up. Renaming a seat leaves its access unchanged. Two seats
  that share a display name each keep their own role's access, looked up by seat key. A verb that names its target by
  a display name two seats share is refused (§10.8.3, "A named target is one seat").
- **The manifest may narrow, never widen.** The narrowing is per seat, never per role. A seat's `[[assistants]]`
  entry may hold a `memory-access` table with any of `repo`, `central` and `handoff`, each set lower than its role's
  value, so two seats of one role, two zones' coordinators for example, can differ. A key it leaves out keeps the
  role's value. A value higher than the policy's is refused when the manifest is read, naming the seat and the key,
  and is never quietly lowered.
- **Nothing widens on its own.** A subagent or helper has at most the access of the seat that started it, on every
  setting. A missing or unreadable setting means none.
- **Writes are the caller's own.** A seat writes only its own handoff (§10.2). `team` lets a seat read another
  seat's handoff but never write it.
- **Named reads stay in the team.** `handoff --read <seat>` for another seat is allowed only to a role whose
  `handoff` is `team`, and only for a seat of the caller's own team.

#### 10.8.3 Where it is enforced

- **The verbs.** Each verb finds its caller (`CODETEAM_SESSION`, through `session_key`) and checks the table before it
  touches a store. `handoff`, `decide`, `decisions` and `milestone-status` use `CommandPorts.memory_check` with the
  scope, kind and action; the program binds it to `verb_access` with `~/.codeteam/machine.toml` and the manifest path.
  Reads need `read` and writes need `read-write`; a read of another seat's handoff passes that seat as `target`.
  A refusal exits non-zero, names the rule, and reads and writes nothing. One exception (ADR 2029 amendment 2): when
  `[memory.policy]` is missing or broken, a seat's own `handoff` read or write (scope `repo`, no subagent, target
  none or the caller's seat) is allowed after the seat check (the seat has an agent in the manifest) and the team
  check below; every other call keeps the policy fault. When a policy is present, its grant applies to the own
  handoff too, so a policy granting `handoff` none still refuses it. `handoff_readable(manifest, seat, *, environ,
  machine_toml, manifest_path, files=None) -> str | None`, in `dan.program.handoff_readable` (its own file, ADR 2080), answers from the same check
  whether `seat` can read its own handoff: `None` when it can, else the refusal reason. `dan.program.verb_access`
  does not re-export the helper. `seat` overrides
  `CODETEAM_SESSION`, and `environ` carries `CODETEAM_TEAM`. Init's carry and `check-team` (§15.10 item 2) use it.
  The cross-zone test `tests/integration/test_rit_runtime_handoff_readable.py` checks the runtime port against the real
  access check with a scratch policy granting `handoff` none. For `handoff --read`, the target is
  resolved first, and the checks then run in this order (loop #8200):
  1. A display name two seats share is refused, naming their seat keys, before any access check (the "named target
     is one seat" bullet below).
  2. The access check runs on the resolved seat key. A name that names no seat is checked as given.
  3. A name that names no seat is then refused as `no session named`. An access refusal therefore takes precedence
     over `no session named`.
  - **A caller with no seat is refused** (§10.8.2: a caller whose key cannot be found has none). That covers a
    shell with no `CODETEAM_SESSION`. Otherwise any agent could clear the variable and pass.
  - **A caller of another team is refused** (Coord-shared #6021). A seat key alone does not name a team, since two
    teams can share one (`orc`).
    - For every session, agent and lane it launches, runtime sets `CODETEAM_TEAM` to the launching manifest's
      `product`, or its file stem when `product` is absent. A subagent inherits it.
    - `verb_access` refuses when that differs from the team of the manifest the verb was handed, and when it is
      unset or empty. The refusal names both teams, or the missing variable.
    - Program code that acts for a seat passes its own manifest's team.
    - The verbs read `CODETEAM_SESSION` and `CODETEAM_TEAM` from the environment as given. A command-line prefix that
      sets either one to another seat or team is a deliberate act, not an accident. The guard's scope is accidents
      (SPEC v5.5 §11; ADR 2033), so the zone guard does not refuse such a prefix. §10.8.7's preflight relies on it:
      it runs `CODETEAM_SESSION=<seat> codeteam2 decisions`. What the check stops is the ordinary mistake: a seat
      running a verb against another team's manifest (Orc #6304; ADR 2034).
  - **A named target is one seat.** `handoff --read <seat>` names its target by seat key, or by a display name only
    one seat of the team has. A display name two seats share is refused, naming their seat keys; nothing is read or
    written. Access is then checked on the seat key, never on the name (§10.8.2, "Aliases are never read for
    access").
  - **A caller is one seat** (loop #7130; ADR 2038). `handoff`, `decide` and `milestone-status` refuse a
    `CODETEAM_SESSION` that names a display name two seats share, naming their seat keys, and one that names no seat
    of the team, as naming no session. Both refusals come before any access check, and each ends "nothing was read
    or written."
  - **Program code that acts for a seat** passes that seat's key, as idle clear does for the seat it clears, and is
    checked as that seat. Program code that reads no store through a verb, such as the status bar's count, is not
    gated.
  - **A subagent that runs a verb** is checked twice. The verb sees only its seat, because a running command cannot
    see the agent type, so it checks the seat's access. The zone guard sees the subagent's agent type on the
    command that runs the verb, and refuses it when the subagent's own row (§10.8.2) does not allow that verb.
- **Direct MOOT tools.** A seat's MOOT tools are set up as two named servers, one for `repo` and one for `central`, at
  the two configured addresses. The repository server is named `moot_repo` and the central server `moot_central`, so
  their tools reach the zone guard as `mcp__moot_repo__<tool>` and `mcp__moot_central__<tool>`, and the guard reads
  the scope from that prefix alone. Until the seats' tool setup gives them those two servers, the plugin's
  `mcp__plugin_mootx01_memory__<tool>` counts as `repo`, since it reaches the team's `repo_url`. The zone guard
  takes the action from the tool: a tool that only reads asks for `read`, and every other tool asks for `read-write`.
  It refuses the call when the agent's access to that server does not allow that action, as it refuses a write
  outside the walls, so a `read` role gets no MOOT write. The guard checks the server and the action, never the
  record a call names. An agent
  with no access gets no MOOT tool. The seats' tool setup is the harness's, which creator owns.
- **What a direct MOOT tool sees** (Bob, 2026-12-24, via creator #5799, on question handoff-moot-read-gap: per-seat
  handoff privacy is deferred; ADR 2031). On a team whose backend is moot, handoffs are records in the repository's
  MOOT, and the guard judges a MOOT call by its server alone. So every role allowed the repository server (`repo`
  `read` or `read-write`) can read every handoff of its team through its direct MOOT tools, whatever its `handoff`
  setting. The `handoff` setting binds only the `handoff` verb and the handoff files. No go-between, guarded file or
  other access layer is added for this, and it does not hold team memory back from going live. The same holds for
  writes: a role with `repo` `read-write` can file a record under any seat's handoff key through its direct tools.
  No separate handoff store, narrower grant or refusal by key is added; per-seat handoff privacy as a whole waits
  on Bob's later decision.
- **Direct file access.** The zone guard refuses a read or write of another seat's handoff file and of another team's
  ledger, unless the table allows it to the agent. A seat's handoff files are both `<team home>/ledger/handoffs/<seat>.md`
  and its old `<seat home>/ledger/reports/handoff.md`, which can be imported at cutover (§15.10) and still holds an earlier
  handoff, so a read of it would get around `handoff`'s `own` and `team` settings. The guard also treats a file in
  `ledger/reports` whose name starts with `handoff.md` (such as `handoff.md.aside`) as an old handoff; matching is
  case-insensitive. Other names such as `handoff-notes.md` are not old handoffs. A seat's own files stay its own.
  - **Which tools read.** `Read`, and a `Grep` whose path is a handoff file or a seat's `ledger/handoffs` folder,
    read that file and are judged by this rule. A `Grep` over a wider folder is not refused for the handoff files
    it passes through: the guard stops accidents (ADR 2033), and refusing every wide search would stop ordinary
    work. `Glob` lists names and reads nothing, so it is not judged.
  - **Whose file it is.** An old `ledger/reports/handoff.md` belongs to the seat whose home is the folder above
    `ledger/`. One in a folder that is no seat's home is refused, so the guard fails closed. The folder is matched
    against each seat's home without regard to case, on every volume: on macOS the resolved path keeps the case
    that was typed. On a case-sensitive volume, a folder that differs from a seat's home only in case counts as
    that seat's. That lets the seat itself in and keeps every other seat out, so no seat reads another's handoff.
  - **Every seat counts.** Each `[[assistants]]` seat of the manifest is a seat of its team, external assistants
    included. A `team` role reads their handoffs as it reads any other seat's.
    - The seat lists are two. `staff` is the orc plus the managed assistants, and launch, teardown and init use
      it, so an external seat is never started or stopped. `seats` is the orc plus every assistant in manifest
      order, external ones included. Handoff, the `decide` and `milestone-status` verbs (to find the caller's seat)
      and the hook's team read it. `dan.model.team.SeatData` carries
      both, and runtime's `Team.seats()` gives the second (ADR 2026). Runtime's environment lookup uses the loop's
      managed sessions: an external seat takes the v1 environment rather than a managed seat's environment. The
      continue owner check also uses managed sessions; for an external seat it returns `unknown owner: ?` without
      reading state or identity and sends nothing.
    - An external seat sends no `codeteam2 say` under its own session. The sender check knows only the managed
      sessions, so a `CODETEAM_SESSION` naming an external seat is refused, as today. Mail to an external seat
      is delivered as before. The loop's API-error check never reads an external seat.
- **Idle clear** reads only the seat's own handoff, in `repo`, through the memory port.

#### 10.8.4 What does not change

- No team's records move. dan-2x's records stay in the MOOT at `127.0.0.1:4242`, which its manifest names as its
  `repo_url` (§10.8.6), and are read as they are. For dan-2x, that MOOT is its repository's store. Moving them to a
  MOOT of the repository's own is a separate switch, decided when it is made.
- The central store is a different MOOT. The central and repository scopes never share an address, and a
  `[memory.central]` that names a team's `repo_url` is refused for that team. Which MOOT is central is machine setup,
  creator's, decided before anyone writes `machine.toml`.
- The status bar counts the repository's question file under every setting.

#### 10.8.5 Isolation tests

These are in the one contract suite, run on the fake, the files store and two scratch MOOT servers, one for each
scope. The files store stands in for `repo` only.
- **Store legs only where a store is touched** (Orc #5986; house design rules 5 and 6). Items 1, 4 and 7, and item 2's
  first sentence (two `repo` instances), read or write a store, so they run on every leg. Items 5, 6, 8, 9 and 10, and
  item 2's second sentence (the caller of team A refused team B), decide access before any store is reached, so they
  run as pure-table rows and on the fake (Coord-shared #7024). A store leg there would prove nothing the fake does not.
- Items 3 and 11 each add one leg per store, which shows the store byte for byte unchanged after the refusal: the
  scratch files store, and the scratch MOOT for each scope.
1. **Scope:** a record written in `repo` is not seen in `central`, and the other way round, for each kind.
2. **Repository and team:** two `repo` instances write the same subject and seat key, and each reads back only its
   own. A caller of team A is refused the decisions, the milestone status and the handoffs of team B.
3. **No-access roles:** a role with none on a row is refused every verb on that row. Both stores are byte for byte
   unchanged afterwards.
4. **Named reads:** a role whose `handoff` is not `team` is refused `--read` for another seat. A `team` role is
   refused a write to another seat's handoff. A read finds no handoff for a seat whose only handoff is its old
   `ledger/reports/handoff.md`, and that file is byte for byte unchanged afterwards.
5. **Helpers:** a subagent or helper of a `repo`-only seat is refused `central`, and one of a no-access seat is refused
   everything.
6. **Direct tools and files:** the zone guard refuses a MOOT call to a server the agent may not use, and a read or
   write of a handoff file or ledger the table does not allow.
7. **Fails closed:** each MOOT run, on both scratch servers, proves its server is scratch as §10.3 says, or fails.
8. **The policy file decides.** These tests run against a scratch policy file, never the catalog's own.
   - Changing one role's entry changes what the verbs and the zone guard allow, with no code change.
   - A role missing from the file has none.
   - A manifest value above the policy's is refused, and one below it narrows the seat.
9. **Aliases carry nothing.**
   - Renaming a seat in `[seats]`, or changing its persona or shipped name, leaves its access unchanged.
   - Two seats given the same display name each keep their own role's access, so a shared alias cannot carry one
     seat's access to another.
   - No access answer reads a persona or shipped-name table. The code holds no such table today, so the two rows
     above, run as pure-table rows and on the fake, prove it.
   - `handoff --read` with a display name two seats share is refused, naming their seat keys.
   - A `CODETEAM_SESSION` holding a display name two seats share is refused by `handoff`, `decide` and
     `milestone-status`, naming their seat keys, before any access check.
10. **Distinct roles:** `spec-guard-check` is refused every verb while `spec-guard` is allowed `repo`. A
   `security-reviewer` subagent has no handoff, and as a session it has only its own.
11. **Machine configuration (§10.8.6):** a missing or broken `machine.toml`, a missing `[memory.central]` or
   `[memory.policy]`, a team on `moot` with no `repo_url`, and a `[memory.central]` whose backend is not `moot`, or
   that has no `url` or has a `folder`, each refuse before any store is touched. The fixtures use a disposable `machine.toml`, catalog copy and folders under
   scratch, never `~/.codeteam` or the pilot catalog.

#### 10.8.6 Where the configuration is found

The program alone reads these settings and passes them to the code that uses them. No other code works out an
address, a folder or a path for itself.

| Setting | Where it is | Keys |
|---|---|---|
| The machine's memory settings | `~/.codeteam/machine.toml`, beside the installer's record `~/.codeteam/install.toml` (SPEC v5.5 §25 step 1, ADR 0138), so machine setup has one home. The folder follows SPEC v5.5 §30's rename when 2.x ports it. | `[memory.central]` holds `backend = "moot"` and the central MOOT's `url`. Any other backend, or a `folder` key, is refused. `[memory.policy]` holds `catalog`, the absolute path of the agent catalog root. |
| The access policy | `<catalog>/products/<product>/memory-access.toml`, where `<product>` is the manifest's `product` key. | §10.8.2. |
| The repository's store | The team's manifest. | `[memory]` holds `backend` (or the one-time pick of §10.4) and, for `moot`, `repo_url`. |

- **Nothing is inferred.** Every address and path is named where the table says, and there is no default:
  - `repo_url` never falls back to the central address or to any built-in one, and a team on `moot` with no
    `repo_url` is refused;
  - the central store is set only from `machine.toml`, and the repository store only from the manifest. The
    program compares the two addresses for one check: it refuses a `[memory.central]` whose `url` is the team's
    `repo_url` (§10.8.4). The comparison sets neither store.
- **A team keeps its records by naming their store.** A team whose records live in today's MOOT (§10.8.4) sets
  `repo_url` to that MOOT's address, which creator does as team setup. The records stay where they are, and the
  address is written down rather than assumed.
- **Who writes what** (creator #3975).
  - **`machine.toml`** is machine setup, and creator owns it. For a release, the installer (`codeteam install`, ADR
    0138) writes it from settings given to it explicitly: the central store's endpoint, and the catalog path, which
    each install sets. It keeps what an operator has already edited, and refuses to write when a required value is
    missing. It never fills in a default.
  - **The manifest's `[memory]` keys** are team setup, also creator's. Dan 2.x's manifest keeps today's effective
    `repo_url`, written out. A new team gets no fallback.
  - **The pilot** runs on injected fixtures only, until rollout.
- **Missing means refused.** A missing or unreadable `machine.toml`, or one with no `[memory.central]`, refuses the
  central scope. One with no `[memory.policy]`, or a policy file that is missing or broken, refuses every verb that
  checks access, so no role reaches a store (§10.8.2), except a seat's own handoff (§10.8.3, ADR 2029 amendment 2). Each refusal names the file and the key.
- **Tests inject them.** A test passes the program a `machine.toml`, a catalog copy and store folders under the
  team's scratchpad, and never reads `~/.codeteam`, the pilot catalog or a live address.

#### 10.8.7 Before access checks go live

Access checks refuse everything when the settings are missing (§10.8.6), so a publish that turns them on before the
settings are right stops every seat's memory. Before the first publish of code that checks access, and again
whenever `machine.toml` or the policy file changes, the orchestrator runs this preflight. It is read-only: no verb in
it writes, and it starts no new service. It runs from the tree to be published, with the live settings
(creator #4847).

1. **The settings are in place.** Creator has set them (§10.8.6, "Who writes what"):
   - `~/.codeteam/machine.toml` parses;
   - its `[memory.policy] catalog` names the live catalog root;
   - `<catalog>/products/dan-2x/memory-access.toml` parses and has a table for every role key in §10.8.2's table;
   - the manifest's `[memory] repo_url` is set.
2. **One granted access.** `CODETEAM_SESSION=<the orchestrator's seat> codeteam2 decisions <manifest>` exits 0 and
   lists decisions, because the orchestrator has `repo` `read-write`.
3. **The refusals.** Each exits non-zero, names its rule, and reads nothing:
   - `codeteam2 decisions <manifest>` with `CODETEAM_SESSION` unset: no seat (§10.8.3);
   - `CODETEAM_SESSION=<a zone coordinator's seat> codeteam2 decisions <manifest> --scope central`: `central` is
     `none` for that role;
   - when `machine.toml` has no `[memory.central]` yet, the same call for the orchestrator's seat: refused, naming
     `machine.toml` and `[memory.central]`. Once central is set, that call is allowed and is checked as a second
     grant.
4. **The record.** The orchestrator writes the commit it ran from, then each command, its exit and its first line,
   into `ledger/reports/memory-preflight.md`, replaced whole, and sends creator the result (creator #4862). Any result other than the one above holds the publish. A
   missing setting goes to creator, and a wrong verdict goes to the zone that owns the check, as a finding.

### 10.9 Cold-start recovery for standing seats (Bob, 2026-12-29, creator #21873; ADR 2086)

Every standing seat (orchestrator, designer, coordinators, Kong, Nagatha, the docs seats, Director) starts and resumes
from the same contract. No new gate and no change to a running session: it applies at the seat's next start, resume or
compaction. The recovery implementation, including handoff provenance, launch-bound turn evidence and mail holding,
landed in squash `xwupwuxxqynsznsqzunkwxmuurqsysqy`; the `/clear` recovery behavior landed in squash
`zvrqutqprrqpsrwlzorunlprsunolkmk`.

1. **One handoff, keyed by team and seat** (Orc #21914, cold-start-team-key). Handoffs are written and read only at
   `seat/<team>/<seat key>/handoff`. A memory at the old `seat/<product>/<seat key>/handoff` is kept as it is, never
   moved, rewritten or deleted, and is never read as this seat's handoff: with two teams of one product it could be
   either's. A team name can equal a product name (dan-2x's manifest names both `dan-2x`), so the key alone proves nothing (Orc #21969, cold-start-key-collision): `TeamMemory` writes each handoff with an explicit `team` field naming the writing team, and reads a record at the key as this seat's handoff only when that field names this team. A record without it, or naming another team, is unproven: it is kept as it is and the seat recovers by item 3. A seat with no handoff at the team key also recovers by item 3. Existing grants on handoff memories carry to
   the team key for the same seat and role; no grant or gate is added, and §10.8.3's legacy write exception covers no
   write to the old key.
   **The one store.** `TeamMemory` is the one writer and the one reader of a seat's handoff, keyed by the
   seat name (§10.2 `handoff`, §10.8.3). No role writes or reads a handoff any other way, and the first prompt names
   `handoff --read`, never a file.
   **Case aliases** (Orc #22474, handoff-case-collision). On a case-insensitive volume, two seat keys that differ
   only in case can name the same stored handoff. Before it reads or writes any payload, `TeamMemory` raises a named
   `TeamMemoryError` when the key's stored entry is an actual alias of a different seat key, meaning the same file
   reached through another seat's spelling. Keys whose files are distinct are untouched: their names and payloads
   do not change, and nothing is renamed or normalized.
2. **Order at start.** Before any queued mail is delivered, the seat is given, in this order: the product's mission
   (the charter), its own handoff through `handoff --read`, and, where the team's memory backend is MOOT, its MOOT
   recall (journal and memories for that seat). Queued mail follows; the scheduler holds it until the seat's first
   turn has taken these in (§13.4 first-prompt rule unchanged otherwise). **When that turn counts as done** (Orc #21904): on the existing turn-end evidence for that first turn (§13.4, the same
   signal that settles a delivered start); if herdr misses it, on the seat's current transcript for this start, read
   only for the same team and seat, showing that turn completed. Elapsed time alone, and activity in an older
   transcript, never count. With no evidence, the mail stays held under §13.4's existing no-turn episode (one fault
   line, the seat held as for any start whose turn is not seen); no new gate, timer or retry is added.
   **Which transcript is this start's** (Orc #22220, cold-start-turn-source). Only the seat-bound launch record for
   this start binds a transcript to it: the record the launcher writes for this team and seat, naming the
   conversation it started or resumed (for Codex, the recovery turn's conversation id). A transcript found any other
   way, such as a glob over session ids or the newest file in a folder, is not authority. The fallback counts only a
   positive completion of the first turn of this start, in the transcript that record names. A missing record, a
   transcript that names another seat or team, or no completed turn all leave the mail held under the existing
   no-turn episode.
   **Launch binding: who does what** (Orc #22253, recovery-launch-binding).
   - *Writer of the conversation id.* Hooks remain the only writer of `.thread.json` (§17 item 6). Loop never writes it.
   - *Binding record (loop).* For each start or resume, the launcher appends one record to the seat's binding history
     in the seat home: `{team, seat, start_id, conversation_id, kind: start|resume, started_at}`. It never rewrites or
     deletes a record. The `conversation_id` comes from the start's own argv for a resume, or from the `.thread.json`
     that hooks write for this start. A `start_id` that has no `conversation_id` yet stays unbound. The current
     binding is the newest record for this team and seat. "Prior" means the records before it.
   - *Reader contract (shared).* `turn_completed(transcript, *, since) -> completed | aborted | none`. This is one pure
     reader over a transcript that the binding record names. It reports `completed` only for a turn that started at
     or after `since` (this start's `started_at`) and ended normally. An aborted or interrupted turn is `aborted`, and
     it never counts as done. The rollout reader's current abort-as-ended rule (`read_codex_rollout.py:47-48`) gives
     way to this. A reader that reads any other way is not authority.
   - *Correlating SessionStart with this start* (Orc #22263). A thread id alone can repeat across resumes. So the
     launcher creates a fresh `start_id` for each start or resume, and passes it to the session in the environment
     as `CODETEAM_START_ID`. The SessionStart hook copies that value into `.thread.json` as `start_id`, beside
     `thread_id`. The launcher binds a conversation to a start only when `.thread.json`'s `start_id` equals its own.
     A `.thread.json` that has no `start_id`, or has another start's id, leaves this start unbound.
   - *Resumed first turn.* After a resume, the first turn of this start is the first turn in the bound conversation
     that started at or after the resume record's `started_at`. Turns before that belong to the prior start.
   - **Evidence producers and owners** (Orc #22539, recovery-evidence-producers).
     - *Hooks: the session record, for every harness.* The SessionStart hook is the only writer of the seat's
       session record. For Codex this is `.thread.json`. For Claude it is `.session.json` in the seat home:
       `{start_id, session_id, transcript_path, source: startup|resume|clear|compact}`, with `start_id` copied from
       `CODETEAM_START_ID`. Each SessionStart that supplies a session ID replaces the record. A SessionStart that cannot be recorded writes nothing and leaves the previous record in place (§17.5): no
       session ID, no `CODETEAM_START_ID`, or an unreadable payload. `clear` is included on purpose (Coord-hooks
       #22749). `/clear` starts a new conversation, so its record replaces the old one. The loop appends a same-start
       clear binding to the seat's history with the conversation id, absolute transcript path and observation time;
       the original launch remains intact. Replayed conversation ids are not appended again, and the newest clear
       binding governs. Turn freshness uses the newest binding's transcript, while evidence for a submitted delivery
       stays with its submission-time conversation and transcript: a marker in a later conversation cannot prove that
       delivery completed. Tracked recovery deliveries carry a fresh delivery marker and record their submission-time
       bindings. Ordinary mail carries a fresh marker and records its binding only when sent under a verified clear
       binding; ordinary mail under a start or resume binding stays untagged, with no delivery-history row or
       delivery-specific pending state. This marker behavior landed in squash `ummyquqyswxxvlynrrnkpoprpqpwpzqz`.
       The loop settles each newest clear once per start and conversation. If it interrupted an unproven startup,
       compaction or ordinary delivery, that delivery is not retyped and the seat enters the ordinary no-turn episode.
       Mail waits with a deduplicated fault when a clear cannot be recorded, its newest transcript contradicts the
       session record, the newest clear is unmatched, or history is unreadable after a known clear. A trusted record
       or a new start resets the fault; replaying an older clear does not replace the newest binding.
       The Claude session hook writes a `clear` record as of squash `llvyumoxvtntuztolounskkkrmxyszmq`. The recovery
       session reader accepts `clear` as of squash `zvrqutqprrqpsrwlzorunlprsunolkmk`. A record whose `start_id`
       does not match is ignored, as above.
     - *Shared: one pure reader.* `turn_evidence(transcript, *, since) -> TurnEvidence(status:
       completed|aborted|none, turn_started_at, api_error: bool)`. It reports the first turn that started at or after `since`, giving
       its status and its own start time. `turn_completed` is this reader's `status`. `turn_started_at` is the
       freshness time in item 3. The reader does no I/O beyond the transcript it is handed.
       *Events read* (Coord-shared #22593). The format is decided per record by its top-level `type`. Claude
       records are `user`, `assistant` and `system`. Codex records are `event_msg`, `response_item`,
       `turn_context` and `compacted`.
       - *Claude turn start:* the first non-sidechain `user` record with text content. `turn_started_at` is that
         record's timestamp.
       - *Claude completed:* a non-sidechain `system` record with subtype `turn_duration` or `stop_hook_summary`. A
         turn that ends in an API error is also completed, as before, and the reader sets `api_error` true for it
         (the turn's last `assistant` record is an API error message). `status` keeps its meaning for every caller.
         Which records count (Coord-shared #23102): only `assistant` records that answer the turn's submitted user
         message, up to its completion record. Output that a local slash command produces, synthetic assistant text
         included, is not part of any turn (local commands are not turns), so it neither sets nor clears
         `api_error`. Only a later model reply in the same turn (a retry that succeeded) clears it. Synthetic assistant
         text that is not an API error message (Claude's `<synthetic>` model) never clears it, with or without a
         command context (Coord-shared #23146).
       - *Claude aborted:* a `user` record that begins `[Request interrupted by user`. An interruption after an API
         error and a later model reply still makes that turn `aborted`; the retry does not prove recovery. This reader
         behavior landed in squash `ornkrwrmwtsvzqlooowxmzskvnlpvzrv`.
       - A local slash command is not a turn. Harness-generated notices and local command output inside a `user`
         record are not submitted user text either, and never open a turn (Coord-shared #22816).
       - *Codex:* `task_complete` is completed, with or without an error. `turn_aborted` is aborted.
       - *Recovery success* (creator #23045, Orc #23050, recovery-api-success). Loop counts a recovery turn as
         recovered only when `status` is `completed` and `api_error` is false. A completed turn with `api_error` true
         is an explicit recovery failure: Loop records it as `recovery_failed: api_error` and takes it to the same
         §13.4 no-turn episode as no evidence, never to success. Other callers of `status` are unchanged.
         *How long it lasts* (Orc #23127, recovery-failure-lifetime). `recovery_failed` is the seat's current
         state, not a persistent last-failure field. It is cleared when a later recovery of the same seat succeeds
         and when a new launch (a new `start_id`) begins. The failure stays in the episode and delivery records as
         history, and clearing it touches no other hold on the seat.
       - *Where the marker sits* (Orc #23050). For a Claude recovery submitted as the `/seat-resume` command, the
         `[delivery <id>]` marker counts only as the exact trailing text of that submitted `user` record's
         `<command-args>`. The `isMeta` record that carries the expanded skill text is never read for the marker and
         never opens a turn. A transcript holding only those two `user` records has no completion: its status is
         `none`.
     - *Loop: compaction recovery.* When loop delivers the post-compaction resume line (`RESUME_LINE`), it appends
       one record `{team, seat, start_id, kind: compact, delivery_id, delivered_at}` to the seat's binding history.
       The recovery turn is the one that carries that `delivery_id` (below). Loop asks
       `turn_evidence(..., delivery_id=...)`; `delivered_at` is for display only.
     - *Which submission started the recovery turn* (Orc #22737, recovery-delivery-cutoff). Claude's deliver and
       Codex's queue only say whether the text was accepted, and no local clock bounds the turn reliably. So
       correlation is by content, never by time. Loop mints a fresh `delivery_id` for each recovery delivery: the
       start prompt, or `RESUME_LINE`. Loop puts it in the delivered text as a trailing `[delivery <id>]`, and
       records it in the binding record (`{..., kind, delivery_id}`; `delivered_at` stays only for display). The
       authority is the transcript. `turn_evidence(transcript, *, delivery_id) -> TurnEvidence` finds the turn whose
       starting user message (Claude `user` record, Codex user message) carries that `delivery_id`, and reports that
       turn's status and start time. `since` remains only for callers that have no `delivery_id`. A `delivery_id`
       that is missing, or that appears on more than one turn, is ambiguous. Ambiguity, like no evidence, goes to the
       existing §13.4 no-turn episode.
     - *No indefinite hold.* A recovery turn without positive evidence goes to §13.4's existing no-turn episode
       (one fault line, the seat held as for any unseen turn). It is never held open with no fault raised.
   - Anything missing, unbound, `aborted` or `none` keeps the mail held under the existing no-turn episode.
3. **Incomplete recall.** When the handoff is missing, unreadable or older than the seat's last recorded turn, or MOOT
   recall fails, the seat falls back to its own prior local transcript, the newest one the seat is authorized to read
   (its own seat, its own team), and says which source it used. It never reads another seat's transcript.
   "Prior transcript" means one bound to this team and seat by an earlier seat-bound launch record (item 2), never one
   found by a global id glob. **Freshness:** a handoff's time, and "the seat's last recorded turn", are both the
   start time of the last completed turn. They are never the time the transcript was observed or read. Observation
   time would make a handoff written inside a turn look older than that same turn.
4. **Reconcile, newest wins.** What the seat recovers is checked against newer instructions and the current state
   (mail since the handoff, the spec, open records); a newer instruction or state replaces the recovered one, and the
   seat says which it replaced.
5. **Holds stay, nothing repeats.** A hold, freeze or pending question in force before the restart stays in force.
   Work the recovered record shows as sent, landed, answered or filed is not sent, landed, answered or filed again.

## 11. One seat end to end (step 2)

Creator asked for this plan on 2026-12-17 (dan-2x #275) and accepted it (#278). It is step 2 of §6. It moves no
caller of the panes port: the scheduler moves to events in step 4, and a team's start and stop move in step 5.

### 11.1 What it proves

Steps 4 and 5 build on these pieces, so this step shows they work together for one seat first:
- the seat's own launch script runs in an hc terminal;
- its first turn ends, and Dan sees that in the events;
- one delivered message's turn ends, and Dan sees that in the events too;
- the seat stops when asked.

### 11.2 The seat

- **Which seat:** the orchestrator seat (`orc`) of a throwaway team made for the run, never a live team. Every
  manifest has one. It is a staff seat, so it needs no lane folder and no zone render, and it starts in the team's
  repository.
- **Launch script:** the one `Team.write_launch_script` writes today, unchanged, with the first prompt in it. Step 5
  rewrites the script.

### 11.3 The four pieces

Each piece takes the terminals port (§6 step 1) as an argument. It lives in the lowest place that both the scheduler
(step 4) and a team's start and stop (step 5) can reach, and never in the scheduler's pane code.

1. **Start.** `Terminals.run` is called with:
   - the seat's agent name;
   - its folder;
   - `bash <launch script>`, as the pane runs it today;
   - the labels of §5: `dan.team`, `dan.zone` and `dan.seat`, plus `herdr.space` (the team) and `herdr.tab` (the
     seat's tab, §12.1) for step 6.

   No `task` is passed, because the first prompt is in the script. `run` returns the seat's address. Dan sends to
   and stops that address, never the name: a later run can reuse a name.
2. **Turn end, from events.** Dan opens the port's event stream for the seat's labels before it starts or sends, so a
   quick turn is not lost to a race.
   - `TurnEnd.read` takes the first `turn` event for the seat's address after the start or the send that has a
     non-null state. It skips a null-state turn event, including hc's exit-time event; if the stream ends without
     a qualifying event it returns no turn outcome. The loop's handling of that exit event is in §13.1.
   - The event's state (`done` or `error`) is the turn's outcome. The `status` event before it carries the message,
     if there is one.
   - A `missed` event means the core dropped events. Dan then reads the terminal with `get` and takes the turn count
     and the status from there.
3. **Deliver.** A transport on the terminals port sits beside `PromptTransport`, and the program picks it as it picks
   that one.
   - It finds the seat's address on each delivery, from the terminal whose `dan.team` and `dan.seat` labels match,
     so delivery still works after the program restarts. No match is `Refused`. Step 4 replaces the label search
     with the address recorded at the seat's start (§13.3).
   - It sends today's `[codeteam]` prompt text (`message_text`) to that address with `Terminals.send`.
   - A `TerminalError` becomes `Refused`, with hc's kind, as herdr's errors do today.
   - As today, a message is marked delivered only after the transport returns.
4. **Stop.** Dan sends `/exit` with `Terminals.send` to the seat's address, then waits for the `finished` event for
   that address, with its exit code, from the stream. The forced stop, Claude's exit dialogs and a kill after a wait
   are step 5's. Step 4 splits this (§13.2): `stop_seat` sends `/exit` and returns, and the `finished` event comes
   through the loop's own stream.

### 11.4 Tests

- **Unit tests:** one set for each piece, against the fake terminals.
- **The `Transport` contract suite:** `lib/dan/contracts/test_transport.py`, with one line per contract in
  `CONDITIONS.md`. It runs against the terminals transport, on the fake terminals and on a real hc, and against any
  stand-in that the scheduler's tests use for a transport. The herdr transport is not added, because step 9 deletes
  it.
- **One end-to-end test at the program** (house rule 7). It runs against a real hc under its own `HC_SESSION` and
  scratch XDG folders, using step 1's fixture moved to where both suites reach it, never copied.
  - `CODETEAM_CLAUDE_BIN` points the launch script at a stand-in agent, so no test starts a model (dan-2x #30).
  - The stand-in grows from step 1's status agent and is not a copy of it. For its first prompt (the script's last
    argument) and for each prompt it is sent, it reports `working`, then `done`, and keeps the prompt's exact text in
    a file in its scratch folder. On `/exit` it exits 0.
    - Step 1's control words (`idle`, `working`, `done`, `error`, `blocked <kind>`, `exit <n>`) keep their step 1
      meaning.
    - Anything else is a prompt. A prompt ends at the carriage return that `send`'s Enter gives; a newline inside it
      is part of the text, so one multi-line `[codeteam]` message is one prompt and one turn.
  - The test checks that:
    1. the seat starts with the five labels;
    2. its first turn ends;
    3. one message put in the throwaway team's mail is delivered;
    4. the stand-in received exactly Dan's prompt text;
    5. that turn's end comes from the events;
    6. the message is marked delivered;
    7. `/exit` ends the seat with a `finished` event and exit code 0.
  - Each wait has a bound. When a wait passes its bound, the test fails and names the wait.

### 11.5 Seen once, not a test

The step 2 lead makes one observation (creator, 2026-12-17, dan-2x #278). It is not a test that the team's check runs.
- **The run:** one real seat, started through its launch script (`bash`, then `claude-home`) with no
  `CODETEAM_CLAUDE_BIN`, in a scratch `HC_SESSION`. It takes one short turn, then gets `/exit`.
- **Already seen (§2):** a `claude-home` turn under hc, and `send`'s answer with its turn number.
- **Still unseen, which this run shows:**
  - whether Claude Code reports its status to hc when the launch script's `bash` starts it;
  - what `/exit` gives: the `finished` event, its exit code, and any dialog.
- **The record:** the lead hands back the event lines, and the designer records them in §2.

### 11.6 Done

1. The four pieces, their unit tests, the `Transport` contract suite and the end-to-end test are on `develop-2.x`,
   and the team's check proves them (§13.9 item 1 says how).
2. The observation of §11.5 is recorded in §2.
3. No caller of the panes port moves in step 2.

## 12. Seat tabs and timed wakes

Bob, 2026-12-18, through creator (dan-2x #320, Orc-Dan2x #321), queued for 2.x. Neither item is tied to hc. Each is
ordered on its own once step 1 has landed, beside step 2 (§6). The designer's calls are recorded in ADR 2006.

### 12.1 Which tab a seat sits in

Bob's layout (Bob through creator, 2026-12-27). Tabs are named by role, never by a seat's persona or display name.

| Tab | Seats |
|---|---|
| `Leads` | The Director (an `[[assistants]]` entry with agent `director`) and the designer (role `designer`). |
| `Orc` | The orchestrator and the Backporter. |
| `Staff` | The spec guard, the integration builder (the lander) and the security reviewer. |
| `Team` | The codeteam script: the loop's own terminal (§15.2). |
| The lane's name | Each lane, as today. |

- **One rule gives a seat's tab.** It is `tab_of`, moved to the lowest place that both the herdr panes and step 2's
  start can reach, `lib/dan/manifest/tab_of.py`, and it is never copied. The fixed tab names are the enum
  `dan.manifest.tab.Tab` (`ORC`, `LEADS`, `STAFF`, `TEAM`); the Backporter is found by `dan.model.is_backporter`.
  `tab_of(session, manifest)` looks up the session's assistant entry, then checks for `orc` or a Backporter,
  Director or designer, and a lane, in that order; all other sessions go to `Staff`. The Backporter predicate
  compares the entry's `role`, or its key when `role` is absent, to `backporter` without regard to case.
- **Who uses it.** The herdr panes use the rule until step 9, and the `herdr.tab` label uses it from step 2.
- **What does not change.** Nothing in `v2/codeteam2/herdr/` changes. Step 6 shows the tabs in the Herdr app.

### 12.2 A timed wake

- **The setting.** An `[[assistants]]` entry may set `timed_wake_min`. The Director's entry sets 30.
- **What the loop sends.** Every `timed_wake_min` minutes, the team's loop puts one REQUEST from `codeteam` in that
  seat's mail, on the seat's own channel: `Timed check (every <n> min): do your full check.` The seat's role says
  what its check is.
- **How it is delivered.** From there it is mail like any other. It starts an absent staff seat, and it waits for a
  turn end.
- **Never more than one waiting.** No timed wake is added while an earlier one to that seat is still undelivered.
  The time of the last one sent is kept in the seat's record, so a restarted loop does not send one early. A due wake
  is one REQUEST: when it starts an absent seat and goes in that seat's first prompt, the same tick adds no second one,
  and the seat's record keeps that one's time (Orc #8672). That holds for every step of the tick, the plan step
  included: whichever step files the due wake first sets the seat's time, and no later step in that tick files another
  (Orc #9333).
- **None while the team is halted, or while the seat is held.**
- **Left out of team idle.** A seat with a timed wake does not count in `team_idle`
  (`lib/dan/patrol/team_idle.py`): neither its state nor its last work counts. Its timed turns would otherwise keep a
  stuck team looking busy, and the TEAM IDLE WITH WORK line would never come.
- **The pilot's launchd job.** `com.codeteam.director-wake.dan-2x` is setup, which is creator's. It is removed when
  the team runs on a Dan that has the timed wake, so the Director is never woken twice.

### 12.3 Done

1. The rule of §12.1 is on `develop-2.x` with its unit tests, and both the herdr panes and the `herdr.tab` label use
   it.
2. The timed wake and the `team_idle` exclusion of §12.2 are on `develop-2.x`, and the team's check proves them
   (§13.9 item 1 says how). The tests show
   that a seat with `timed_wake_min`:
   - gets one REQUEST per period;
   - never has two waiting;
   - gets none while the team is halted;
   - is ignored by `team_idle`.

## 13. The scheduler on events (step 4)

The designer's plan for step 4 of §6, written from the lanes' §7 confirmations (Orc #7323, #7327: each lane's
`reports/m4-s7-confirm.md`). It follows the plan's order, as step 3 did (creator #3005), and ADR 2039 records it.

Step 4 moves onto the terminals port everything the loop does to one seat: learning its state, starting and stopping
it, delivering to it, and watching it. A whole team's start, stop, halt and restart, the loop's own terminal, the
forced stop and Claude's exit dialogs are step 5's. The panes port and the herdr code stay until step 9, but after
step 4 the scheduler reaches a seat only through the terminals port.

### 13.1 State from events

- **One stream.** The loop opens one event stream for its team's label (`dan.team`) when it starts, and keeps it open.
  Each tick takes the events that came since the last tick, in order.
- **A seat's state** is the last `status` event for its recorded address (§13.3): idle, working, done, blocked with
  its kind, or error.
- **A turn has ended** at each `turn` event for that address with a non-null state. Its state (`done` or `error`) is
  the turn's outcome, and the `status` event before it carries the message, as §11.3 piece 2 says. At a seat's exit hc
  sends a `turn` event with state null (§2, 2026-12-27): the loop logs and skips it, without counting a turn or changing
  the first-turn flag, and continues processing later events. This replaces the counting of herdr's `state_change_seq`
  and completed turns.
- **A seat has ended** at a `finished` or `lost` event for its address, with the exit code. It is then absent.
- **What the stream cannot answer.** At the loop's start, and after a `missed` event, the loop reads its team's
  terminals with `list` and takes each seat's state and turn count from there.
- **A stream that ends.** When hc closes the stream, `take` returns no events and the stream reads `ended`. The loop
  opens a new stream on its next take and counts the gap as a `missed` event (Orc #8874).
- **One-shot commands** (`status`, `up`, `down`, `launch`, `sleep`, `halt`) read with `list` and `get`, and open no
  stream.
- **No scheduler code reads screen text to learn whether a seat is working, idle or finished** (§8 item 2).

### 13.2 Starting and stopping one seat

The seats the loop starts and stops itself (a start for mail, a swap, an idle exit, a restart when safe) start
through step 2's `start_seat` and stop through its `stop_seat` (§11.3 pieces 1 and 4). The loop cannot learn a
seat's state from hc unless the seat runs in hc, so these move with the state, in step 4. A whole team's start and
stop, `halt`, the loop's own terminal, the forced stop, the kill after a wait and Claude's exit dialogs stay step 5's
(§6, §11.3 piece 4).
- **A stop does not wait** (Coord-shared #7431). `stop_seat` sends `/exit` and returns. The loop learns that the seat
  ended from the `finished` event in its own stream (§13.1), as it does for any seat. Step 4 has no separate wait
  call. Step 5 writes one when its one-shot commands (`down`, `sleep`, `halt`) need it.
- **`halt` on a seat in hc, until step 5** (loop #8623, Orc #8626). `halt` stays step 5's, but step 4 already puts
  seats in hc, and a halt that cannot end them fails. Until step 5, `halt` ends a seat that has a live run record
  (§13.3) through the terminals port: `Terminals.interrupt` at the recorded address, then `stop_seat`. With `--wait`
  it reads `get` for that address until it is no longer live, as a one-shot command reads (§13.1), within halt's
  existing wait. A seat still in a herdr pane keeps today's halt path. The forced stop and the kill after a wait stay
  step 5's.

### 13.2.1 Finding hc

- **The socket** (Orc #7404). Dan finds hc's socket in the order hc's own docs give (herdr-core repository,
  `docs/security.md`, "State and endpoints"): `HC_SOCKET` when set; else `$XDG_RUNTIME_DIR/herdr-core/<session>.sock`;
  else `/run/user/<uid>/herdr-core/<session>.sock` when that folder exists; else the session's state folder,
  `<XDG_STATE_HOME, or ~/.local/state>/herdr-core/<session>/<session>.sock`. `XDG_RUNTIME_DIR` is normally unset on
  macOS, so the state folder is where the socket is on this Mac. One resolver does this, in the lowest place that the
  deck and the program both reach. Dan does not read hc's config file, so `HC_SOCKET` is the one override it honours.
- **The session** is the team's own, `dan-<product>` (§15.1). The program derives it when it builds the team and
  passes it to the resolver; no caller reads `HC_SESSION` to choose it. hc's own default session is named
  `default`.

### 13.3 Which terminal is the seat

- **The recorded address.** `start_seat` returns the address `run` gave. The loop writes it in the seat's record
  (§13.7) before it sends anything. `send`, `keys`, `interrupt`, `read` and the stop go to that address only.
- **Not live is absent.** A run whose record has `ended_at` (§13.7), or whose address `get` does not report live, is
  an absent seat, and nothing is sent to it. A seat with no recorded address is absent too: the loop holds its mail
  as `not_found`, without reading a herdr pane for a draft. A stop logs `no recorded terminal address` and returns
  without setting a retry backoff. A transport opens no stream, so it cannot see a `finished` or `lost` event itself:
  it relies on the record, and checks with `get` before it sends (Coord-shared #7477).
- **Delivery uses the record too.** §11.3 piece 3's transport finds the seat's address from the seat's record, not
  from a label search. The record is on disk, so delivery still works after the loop restarts.
- **Labels are for people and for step 5.** `hc ls` and the Herdr app show who a terminal is by its labels. A live
  terminal that carries a seat's labels but is not at its recorded address is not that seat. The loop never sends
  to it or stops it, and it reports the terminal once in the log and to the orchestrator.
- **The address replaces the identity checks.** For a seat in hc, `identity_refused`, `typing_refused`,
  `capture_identity` and `recover_unknown_owner` retire. Runtime asked for a birth token (Orc #7323). hc's docs do
  not say that an address is never given out twice, so step 4 proves it: a row of the terminals contract suite runs
  a terminal, removes it, restarts the suite's own core, and runs again, and checks that no address comes back. The
  fake keeps the same rule. If the row fails on a real hc, the identity checks stay and the lead reports to the
  designer. hc's terminal record has a pid and no birth token (shared's question 4), which is why the address, not
  the pid, is the identity.
- **Runtime's tools** that type to a seat or read its screen (`codeteam-continue`, `codeteam-type-all`) take the
  seat's recorded address from its record and use the terminals port, as the loop does. Both tools select the screen
  reader by the seat's harness. Claude seats keep their existing checks; non-Claude seats, including Codex, are held:
  `codeteam-type-all` sends neither the requested command nor Escape, and `codeteam-continue` sends no `continue`.
  For an unknown harness, type-all leaves the seat unreached with the lookup error; continue skips the affected
  recorded team or individual herdr seat. An unmatched herdr seat uses the team's default harness.
  - **Continue's team sessions.** `codeteam-continue` opens terminals separately for each team that is not stopped,
    using `dan-<product>` from the manifest's product word or, when absent, its file stem. `HC_SESSION` does not
    select the team's session. A team whose hc does not answer contributes no live hc seats; a manifest or team
    that does not load is skipped without stopping the sweep.
  - **Codex seats are held.** Both tools hold every Codex seat (§17): they never type into it, so never into a
    Codex approval or idle pane. An invalid `harness` value is handled as the paragraph above says: type-all leaves
    that seat unreached and reaches the rest; continue skips that seat's whole recorded team (its idle-seat list
    raises), and the other teams still run.
  - **Per seat, §17.1 and §17.2** (qttrkyuq#5). Each tool takes a seat's harness from that seat's manifest entry,
    else the team's `harness`, else `claude`, never from the team as a whole; so in a mixed team only the Codex seats
    are held, and their launch, `CODEX_HOME` (`<team folder>/codex-home`) and profile are §17.2's per seat. The v1 side
    (`cmd_launch`, `regenerate_launch`, `resume_here`) starts only Claude: it refuses or skips Codex, agy and Grok
    seats by name, writes no v1 launch script for them, and never resumes them on a Claude transcript.
  - **Which seats there are** (Orc #8121). A tool learns a team's seats from that team's run records (§13.7): each
    record whose run has no `ended_at` names a seat and its address, and `get` says whether the address is live and
    what its state is. A tool never finds a seat in hc with the panes port's `agents()`, which lists herdr panes, nor
    by searching labels. A seat with no live run is absent, and the tool leaves it alone.
  - **A seat still in a herdr pane.** Until step 5 moves a whole team's start into hc, a seat that a team start put
    in a herdr pane has no run record. The tool keeps today's herdr path, `agents()` included, for such seats only,
    and that path leaves with step 5. A herdr pane whose seat has a live run record is not that seat (the labels
    bullet above), and the tool skips it.

### 13.4 Delivery and the holds

- **A person's draft.** `send` waits for a person's unfinished draft, for at most 60 seconds after their last key
  (hc's schema). That is accepted for 2.x, as §3 already says. The draft reader (`draft`, `typed_text`, `_is_rule`,
  `_by_intensity`), the typing hold and the draft alert retire for a seat in hc. `_input_line` stays while
  `agent_view` does, since that reader finds the agent list from the input box. Loop's question 1.
  - **A seat still in a herdr pane keeps the draft hold until step 5** (Coord-runtime #8972). No hc `send` waits for
    its person's draft, so the herdr path that `codeteam-type-all` and `codeteam-continue` keep (§13.3) includes the
    draft read and the typing hold. They retire with that path at step 5.
  - **The loop never sends to a herdr pane** (loop's m4-delivery-holds-2, Orc #9444). The 2.x loop delivers only
    through the terminals port to a seat's recorded address (§13.3). A seat with no live run record gets no mail from
    it: the mail stays queued and is held, never typed into a herdr pane. No team runs its seats in herdr panes under
    the 2.x loop, because teams move to hc whole at the switch (§8), so this costs no delivery. A sending herdr path
    would need the identity checks that §13.3 retires.
- **Mail in a startup prompt.** The loop retains the startup message IDs until the transcript tail shows an assistant
  record with a nonempty, non-synthetic model and a timestamp at or after that start. It checks for that answer even
  if the seat has exited. Without one, it puts delivered startup mail back in the queue if the seat is absent after
  the start grace, or once a prior tick has recorded a turn. Until then the IDs stay associated with the start.
  Putback checks the saved start time under the team state lock so it cannot requeue mail for a different start.
- **The Enter.** hc presses Enter itself. A `send` that answers `started: true` delivered the message; the turn's end
  comes later from the events. A `send` that answers `started: false` started no turn: the message is not marked
  delivered, and it goes through the no-turn path that `redeliver` already has. `own_paste`, `own_paste_enter` and
  `sent_text` retire. Loop's question 2.
  - **A slash command is delivered when `send` returns** (loop's m4-delivery-holds-2, Orc #9278). A command the loop
    types for the program itself, text that begins with `/` (`/clear`, `/compact`, `/mcp reconnect`, `/exit`), is run
    by the program and need not start a turn: §2 saw `/exit` answer `started: false` and take effect. So a `send` of a
    slash command that answers with `started` true or false has delivered it, and it never goes through `redeliver`,
    because typing `/clear` or `/compact` again repeats its effect. A `send` that fails (a `TerminalError`) is a
    failure as for any message. Where the loop needs the command's effect, it reads it from what follows, as the
    `finished` event after `/exit`. The no-turn path is for mail, which must start a turn.
  - **`/compact` starts the compaction grace when it is delivered** (Orc #9444). The grace that keeps the next mail
    from being typed into a compacting session starts when the `send` of `/compact` returns, whether it answered
    `started` true or false. With `started: false` no turn event follows, so the grace is the only thing that waits
    out the compaction.
- **A seat in `error` takes mail.** `error` stays its own state (§13.1), so `status`, the watchers and the run record
  can name it, and no code maps it to `idle`. A turn that ended on an error leaves the program at its input box, so
  the delivery rule takes mail for a seat in `error` as it does for one in `idle` (Orc #8672).
- **A subagent's view and the task list.** No hc event says which view Claude shows or where its focus is. Until the
  observation of §13.6 shows that `send` reaches the main conversation while a subagent's view is open or the task
  list has focus, `agent_view`, `view_key`, `task_list_focused` and `leave_view` stay, reading through
  `Terminals.read` and pressing through `Terminals.keys`. The observation (§2, 2026-12-26) showed that `send` reaches
  a subagent, not main, while its view is open, and that neither `started: true` nor a `turn` event shows that main
  took the text. So all four stay.
  - **`agent_view` reads only what a typed line cannot make** (loop #8885, Orc #8891). In plain text a person's
    draft `Message @x…` looks the same as the empty box's placeholder in a subagent's view, so the placeholder check
    retires, as the draft reader did, because it needed faint text. `agent_view` decides from the agent list below
    the input box alone: `main` marked ⏺ is the main conversation, and `main` marked ◯ shows the row marked ⏺. With no
    list, no `main` row or no row marked ⏺, it reports the main conversation. So a draft never holds a seat's mail,
    and the walk back never presses a key into a person's draft.
- **A permission prompt** stays Dan's (§4). `blocked` with kind `permission` is what starts the read. The command
  and the No still come from the screen, read with `Terminals.read`, and the answer goes with `Terminals.keys`.
  `permission_prompt`, `plain` and `QUESTION` stay (§7).
- **The exit dialog**, `confirm_exit` and `halt`'s own screen read are step 5's. The loop's `confirm_exit` answers a pending stop only when the seat's record has a recorded terminal address; an identity alone is not enough. With no pending stop or no recorded address, it leaves the dialog for a person without reading or sending keys or setting a hold, and records only that the dialog was checked. When a tick's late-dialog or screen-hold path has already read the screen, `confirm_exit` uses that text rather than reading it again.
- **Working while a helper runs.** A seat that hc reports as `working` while a background shell or subagent runs is
  working, even at an empty input box (§2, 2026-12-26). Its mail waits for its next turn end, as for any working
  seat, and the watchers judge a stall from transcripts and mail (§13.5), not from how long it has been `working`.
- **The screen pass** of each tick runs only for a seat that is blocked or that has a view hold open.
- **A reader that stays** reads only what `Terminals.read` returns, which is the screen as plain text with no colours
  (hc's schema, `terminal.read`). The draft reader needed faint text, and it retires. A reader that needs more than
  plain text is reported to the designer rather than kept on herdr (shared's question 1).
- **The `Screen` protocol** keeps only the readers that stay: `permission_prompt` and `plain`, and, until §13.6's
  observation decides them, `agent_view`, `view_key`, `task_list_focused` and `retry_line`; it kept all four (§2,
  2026-12-26). `exit_dialog` stays until
  step 5, which owns the exit dialog and `confirm_exit` (Coord-shared #7542). The rest leave it.
- **First-prompt mail is taken once it is answered** (loop trial F3, ADR 2077). The mail a start carries in its first
  prompt is taken once the seat's transcript tail shows an assistant record with a nonempty, non-synthetic model and
  a timestamp at or after the start, even when the seat has exited or an API error follows that answer. It is put back
  to the queue, and delivered as queued mail is, when the seat is absent `START_GRACE_S` after its start, or when a
  turn counted at an earlier loop tick ended with no such answer. A seat blocked at a login screen keeps the mail until
  one of those holds. Putback checks the saved start time under the team state lock, so it does not requeue mail for a
  different start. The first-turn flag (`first_turn_seen`) is not changed by this.

### 13.5 The watchers

- **API error.** A `turn` event with state `error` is the API error, and the message of the `status` event before it
  is the line. `api_error` retires. The transcript check `ended_on_api_error` stays where it decides something the
  event does not.
- **API retry wait.** The Esc becomes `Terminals.interrupt`, confirmed by the seat's idle status, and `insert_mode`
  retires. Claude has not been seen to report a retry wait in a status message, so `retry_line` stays, reading through
  `Terminals.read`, and the transcript's pending request still opens the episode. It retires once a status message
  during a retry wait is seen and recorded in §2. Loop's question 4.
- **Blocked too long.** The alert's trigger is `blocked` status, with the kind named in the alert.
- **`api_stall` and `hung_helpers`** read transcripts and mail, not the screen, and do not change.
- **A seat that exited.** After a `finished` event for a seat the loop stopped, the loop removes the terminal with
  `rm`. A seat that exits on its own keeps its terminal, so what it printed can be read, as 1.x keeps its pane.

### 13.6 What Bob sees, and what is seen once

- **`show_in_herdr` retires in step 4.** Once seats run in hc, no herdr pane shows a seat, so there is nothing for
  the sidebar to mark. What the Herdr app shows of a seat's mail and holds is step 6's. Loop's question 6.
- **The deck** takes its lists of seats and their states from the terminals port, not from herdr's panes. Its own
  `--pane` launch stays until step 5.
- **The plugin's focus lookups** (`focused_agent`, `focused_workspace_label`) are herdr TUI lookups and wait for step 6
  or 9.
- **The herdr workspace and tab** (`workspace`, `tab_id`, and program `session.py`'s `_workspace`) stay for the loop's
  own terminal until step 5, and for placement until step 6. The tick does not call them for a seat.
- **Records that go.** `draft_since` and `draft_alerted` go with the draft reader. The deck lane stops showing them.
- **Seen once, not a test.** The step 4 lead makes one observation, as §11.5 did: one real seat in a scratch
  `HC_SESSION`, started through its launch script with no `CODETEAM_CLAUDE_BIN`. With a subagent's view open, and
  again with the task list focused, the lead sends one short message and hands back where the text went and whether
  a turn started. If the run meets an API retry wait, the lead hands back the status lines seen during it. The
  designer records the lines in §2.

### 13.7 The seat's run record

The Director's telemetry item D (Director-Dan2x #6296): step 4's record of each run is written before anything is
sent to it, so a later count needs no migration.
- **Each run of a seat,** kept under the seat's state key, which names the seat, so the record holds no separate seat
  field (loop and Kong, Orc #7729): its address, when it started, the address of the run before it (none for a first
  run), the reason it was started (mail, swap, restart, recovery after the loop or core restarted), and a parent
  that is empty for a seat and that step 8 sets for a helper.
- **When a run ended** (Coord-shared #7477): `ended_at`, with the exit code when one came. The loop sets it on a
  `finished` or `lost` event for the run's address in its stream. At the loop's start and after a `missed` event,
  where it reads with `list` (§13.1), it also sets it for a recorded run whose address is no longer live, so a loss
  while the loop was down still ends the run. The record's live address is none for a run with `ended_at`.
- **Each delivery:** the message, the address, and the attempt, which counts up with each redelivery of that message.
  - **Kept for the live run only** (loop's m4-delivery-record, Orc #9655 and #9756). The record keeps the delivery
    entries of the seat's live run. When a run ends (`ended_at`), its entries leave the record and two counts take
    their place: the messages delivered to it and the redeliveries among them. A seat keeps one run record, which the
    next start replaces, so the counts last there only until then. Their history is one run-end line the loop writes
    through its log (`Runtime.log`) wherever it sets `ended_at` (the state watcher and the start that replaces an
    ended run; loop #9765). The line names the seat, the run's address, `ended_at`, its exit code when one came, and
    the two counts. A run ended by the state watcher and started again in the same tick gets one end line, not a
    second one from the start; a start that finds a run lost while the loop was down records and logs its end. If the
    start is refused by its grace period, that end remains on disk. So the record stays bounded, and the count the Director's item D asks for is in those log lines
    with no migration and no new store. A message redelivered to a new run starts its attempt count
    again, since the new run is a fresh program.
  - **One lost entry is accepted.** A start by another process in the same tick can overwrite one delivery entry, the
    same window `last_mids` already accepts. It costs at most one count in one run's run-end line, and the message itself is
    still delivered or held as §13.4 says.
- **Recovery.** After the loop restarts, it reads the records back. It never rebuilds them from labels. When a newer
  on-disk start is merged into state, its `slash_sent` value comes with the other start fields.
- **One run at a time.** A seat has at most one live run. A start for a seat whose recorded address is live is
  refused.

### 13.8 Tests

- **Unit tests:** one set for each moved piece, against the fake terminals.
- **Contract suites:** the terminals suite gains the row of §13.3, on the fake and on a real hc. The `Transport`
  suite (§11.4) delivers to the recorded address, on the fake terminals and on a real hc.
- **One end-to-end test at the program** (house rule 7), grown from §11.4's, against a real hc under its own
  `HC_SESSION` and scratch XDG folders, with the stand-in agent, so no model starts. The loop of a throwaway team:
  1. starts a seat for one message, and records its address;
  2. delivers the message, and sees the turn end from the events;
  3. takes the seat's state from the events, and shows it as `blocked` with its kind when the stand-in reports
     `blocked permission`;
  4. stops the seat when it has been idle past the team's limit, and sees the `finished` event.
  Each wait has a bound. When a wait passes its bound, the test fails and names the wait.

### 13.9 Done

1. The pieces of §13.1 to §13.5 and §13.7, their unit tests, the contract rows and the end-to-end test are on
   `develop-2.x`, and the team's check proves them. While the team runs with Jin off (`land.jin = 0`, as dan-2x
   does), that check is the team's Make targets; with Jin on, it is Jin (Kong via Orc #7357).
2. The scheduler reaches a seat only through the terminals port. The loop's own terminal and a whole team's start,
   stop, halt and restart (step 5) are the exceptions.
3. The readers and checks that §13.3 to §13.6 retire are deleted, each confirmed by its lane first (§7). The readers
   that stay read through `Terminals.read`.
4. The address row of §13.3 passes on a real hc.
5. The observation of §13.6 is recorded in §2.

## 14. The Director's reports

Bob's rule for the Director's reports, live in Dan 1.x as hotfix `ae9be9f66` and carried into Dan 2.x by creator
#9050. The Director (an `[[assistants]]` entry whose agent is `director`) keeps source and project files read-only,
and it may save a report it was asked for.

- **MOOT first.** The Director files the full Markdown with `moot_file_memory`: kind `prose`, a descriptive subject,
  location `directors/<team>/reports/<slug>`. It reads the report back with `moot_memory_get` and sends the memory id
  with its reply. If a write's result is uncertain, it looks the report up before it tries again.
- **A Markdown file only when MOOT fails.** During a MOOT outage, or after a failed write, the Director runs
  `codeteam2 say <manifest> reports <Director> REPORT <YYYY-MM-DD-topic>.md '<report>'`. That saves the report as a new
  file in its own `design/<Director>/ledger/reports/` and sends no mail. The Director reads the file back and sends its
  path. The command refuses:
  - a sender that is not the current team's Director: the manifest must be `CODETEAM_MANIFEST`, the sender must be
    `CODETEAM_SESSION`, and the sender must be a non-external assistant whose agent is `director`;
  - a channel other than `reports`, a name that is not a plain basename ending in `.md`
    (`[A-Za-z0-9][A-Za-z0-9_.-]{0,159}\.md`), and an empty report.
  The file is always new, never overwritten, with mode 0600, and no folder on its path from the team root down may be
  a symlink: the team root itself, `design`, the Director's folder, `ledger` and `reports`. Folders above the team
  root are the machine's own setup, which no seat writes, and they are followed as they are (Orc #9326; as hotfix
  `ae9be9f66` does). It is synced and read back. If the read-back differs, the file is removed and the command fails.
- **The guard.** The Director's read-only guard lets through `moot_file_memory` and the `REPORT` command for its
  reports, as this section grants. It also lets through what the memory verb table (§10.8.3) grants the Director:
  `moot_write_journal`, `moot_file_fact` and `moot_retire_fact`, by the same memory check as any seat, and the
  `codeteam-question` command, whose access the command's own check decides (§10.8.3's row for it), not the guard. It
  lets through the Director's own mail (`codeteam2 say`), since a reply is how its answers reach anyone (hooks'
  port-director-reports, Kong, Orc #9295). That mail goes, under the Director's own session and the team's own
  manifest, only to the team's orchestrator, its designer, `creator`, `codeteam` and the team's users (Bob), one or
  several of them. A message is refused whole when any recipient is `all`, a lane or any other seat, or when it is
  sent on a `link:` channel or on an external assistant's channel (Kong, nsoowusx), so the Director's answers reach
  the workshop and never steer the floor around the orchestrator (Kong #9883, Orc #9886). The guard also lets through
  the session's own task list (`TaskCreate`, `TaskUpdate`, `TaskList`, `TaskGet`), which every seat keeps and which
  writes nothing outside the session (Orc #9362; nsoowusx#1). Nothing else that writes gets through: no file edit, no
  other write tool and no other command. The guard knows the Director only from the team manifest. When that manifest
  cannot be read, it fails closed for every staff session but the orchestrator's (SPEC v5.5 §11, "A team manifest the
  guard cannot read"), so a Director never gets an ordinary seat's writes because of the fault.
- **The Director's folder and its includes** (as Dan 1.x's Director seat, `e1c24cd97`; loop and runtime, Orc #9425).
  Claude Code's approval of a folder's external `CLAUDE.md` includes (`hasClaudeMdExternalIncludesApproved`) is given
  to a Director's folder only when every `@` import in its `CLAUDE.md`, outside code fences, resolves inside the team's
  `<root>/team/claude/rules`. Both the import and the rules folder are resolved through links before comparison.
  Backtick and tilde fences are recognized by kind and length, with at most three leading spaces; a closing fence
  must be at least as long as the opener and have only whitespace after it. When an import is outside, or its path
  cannot be resolved, approval is withheld, and cleared if it was set, and one line names the Director and that
  import; the check never raises, and it goes on to the other Directors (Kong #10711, ADR 2044). So a read-only seat loads only the team's own rules. The check reads
  the Director's own `CLAUDE.md` only, not the imports inside the rules files it reaches. Those rules files are
  workshop files: the guard keeps every floor agent out of them, and they change only through the designer on Bob's
  word, so what they import is the workshop's choice (Kong, runtime's svtxstpw, Orc #10084). The Director
  seat's check (`dan.seat`) sets or clears that flag, and is the only code that does. It merges the flag changes
  into a fresh read of the supplied Claude configuration and moves the result in atomically, with up to five attempts
  and a 1.5-second sleep after each write. A missing configuration is created when a flag must be set, with one line;
  an invalid or non-object JSON configuration is left untouched, with one line. The writer changes no other key.
  Every path that starts a
  Director, loop's start and restart included, runs that check first and writes no flag of its own, so a restart
  never keeps a stale approval (security finding mksotomu#1, Orc #10765, ADR 2044). Every other writer of trust entries (`approve_dirs`
  in `team up`, `init`) gives a Director's folder the trust entry alone and leaves the includes flag as it is.
  If the loop's check fails with an error, the loop logs one line, refuses that Director's start and continues the
  tick. The check runs even when the manifest sets `trust = false`. With that setting, loop's `approve_dirs` omits
  `hasTrustDialogAccepted` but still writes `hasClaudeMdExternalIncludesApproved` and
  `hasClaudeMdExternalIncludesWarningShown` for non-Director folders when the installer permits the write; it reports
  that no trust entries were written.
- **The role text carries it.** Wherever Dan renders the Director's role, the text holds this rule, and it outranks
  the generic memory and handoff guidance. A role regenerated, a new Director seat and an upgrade all keep it. Where
  the role text comes from the agent catalog, which is creator's, creator carries it there.
- **Done:** on a throwaway team, never a live one:
  1. a real Director report is filed in MOOT, read back, and its id sent;
  2. with MOOT unreachable, the `REPORT` command writes its file and reads it back;
  3. a regenerated Director role still holds the rule.
  The landing evidence goes to creator.

## 15. A whole team on hc (step 5)

The designer's plan for step 5 of §6 (M5, Bob through creator, 2026-12-26). ADR 2051 records it.

Step 4 moved everything the loop does to one seat onto the terminals port. Step 5 moves the rest of a team's life
there: the team's hc session, the loop's own terminal, `up`, `down`, `halt`, `unhalt`, a whole team's restart,
Claude's exit dialog, the forced stop and the kill after a wait, and the team's return after a reboot. After step 5,
no Dan command needs the herdr server to start, stop or bring back a team. Where Bob sees the team in the Herdr app
is step 6's; the panes port and the rest of the herdr code are deleted in step 9.

Each piece below is ordered on its own, in this order, and can go to a lane when the one it names before it has
landed. Pieces 15.1 and 15.2 come first; 15.3 to 15.6 can then run side by side; 15.7 comes last.

### 15.1 The team's hc session

- **One session per team.** A team runs in its own hc session, named `dan-<product>`, where `<product>` is the
  manifest's product word. The program derives the name when it builds the team, in the one resolver of §13.2.1;
  no caller chooses it; every caller derives it through `team_session`, and the manifest has no field for it. `HC_SESSION` set in the environment no longer picks the
  session for a team command. A scratch run (a test, an observation) passes its own session to the resolver.
- **Starting the core.** `up`, `unhalt` and `ensure-loop` make sure the team's hc core is running before anything
  else. They do it through one new call on a small port, `lib/dan/ports/hc_core.py`: `ensure(session)` starts the
  core when none answers on the session's socket and returns whether it started one; `stop(session)` stops it. The
  adapter runs hc's own server commands; a fake stands in for it in unit tests.
- **A clean environment.** The core passes its caller's environment to every seat it starts (§2, 2026-12-20), so
  the adapter starts it with nonempty `HOME`, `USER`, `LOGNAME`, `LANG`, `TMPDIR`, `PATH` and
  `CODETEAM_CLAUDE_BIN` from the caller, then what the team's manifest sets for its seats (which can override those
  caller values), and `HC_SESSION` set to the team's session. `XDG_RUNTIME_DIR`, `XDG_STATE_HOME` and
  `HC_SOCKET` pass through only when the caller has them set, as a scratch run does, so the core, `stop` and the
  resolver of §13.2.1 all name one socket. No `CLAUDE_CODE_*` variable and no task list of the caller reaches a
  seat.
- **Shared pieces landed.** `team_session(product)` returns `dan-<product>`. The socket-path resolver and
  `SocketTerminals.for_session` take the session explicitly; the deck and continue terminal openers also take a
  session name. `HcServer.ensure` checks the socket, starts `hc server start` if it does not answer and waits up to
  ten seconds for an answer; it returns `False` if the socket already answered and `True` after starting the core.
  `stop` runs `hc server stop` only when the socket answers. An empty session or a socket that still does not answer
  after start raises `TerminalError` with kind `core_unreachable`. The fake tracks running sessions independently.
  These shared pieces do not by themselves complete the team lifecycle in §15.

### 15.2 The loop's own terminal

- **The loop runs in an hc terminal**, started with `Terminals.run` in the team's session, labelled with the team
  (`dan.team`) and `dan.seat` = `loop`, in the team's root folder, running `codeteam2 run <manifest>`. `run.lock`
  still keeps a second loop from running.
- **Is the loop alive** reads two things: a live terminal with those labels, and a heartbeat newer than three poll
  periods or 60 seconds, whichever is longer, so one slow tick does not get a healthy loop killed. The loop writes
  the heartbeat at the start and the end of each tick, so a tick that raises still leaves one. Either missing means the loop is not alive, and `up` or `ensure-loop` starts it: when a terminal is live
  but its heartbeat is stale, it is removed with `kill` and `rm` first.
- **Landed loop wiring.** `up`, `ensure-loop` and `unhalt` through `up --resume` ensure the team's hc core; the
  loop terminal is named `loop`. When the loop is not alive, every terminal with its team and loop labels is removed;
  live terminals are killed first, while finished terminals are removed without a kill. `ensure-loop` does nothing
  when the team lacks its `up` marker, has a `down` marker, or is halted. The core's seat environment comes from the manifest's
  expanded `[env]` table.
- **What retires:** `ensure_daemon_pane`, the herdr `ensure_server` calls in `up`, `ensure-loop` and the loop's run,
  and `pane_run` for the loop have been removed. The deck's `--pane` launch moves the same way, labelled `dan.seat` = `deck`.
- **A deck refresh** starts the listed teams' session reads before it builds the team rows, with one shared
  15-second deadline for those reads.
- **A deck for several teams** has no one team's session, so it runs in its own session, `dan-deck`, which it
  starts through `hc_core.ensure` the same way. It belongs to no team, so no team's `down` or `halt` ends it. A deck
  for one team runs in that team's session.

### 15.3 `up` and `unhalt`

- **`up`** keeps its order and its options: write the `up` marker and remove `down`; ensure the core (15.1); render
  the roles; approve the session folders; start each standing (staff) seat that is absent, not held and not halted,
  with `--resume` as asked; start the loop (15.2). It no longer starts the herdr server or makes a workspace.
- **`unhalt`** removes `HALTED` and runs `up --resume`, as now.
- **A team's restart** is `down`, then `up --resume`. There is no separate command. `restart-when-safe` stays as it
  is: it marks seats, and the loop ends each one through `stop_seat` when it is safe (§13.2).

### 15.4 `down`, the wait, and Claude's exit dialog

- **`down`** writes the `down` marker, waits one poll for the loop to see it, and stops every seat with a live run
  record through `stop_seat` at its recorded address, as now.
- **The wait.** Step 4 left the wait to step 5 (§13.2). `down`, `sleep` and `halt` wait for a seat to end by reading
  `get` at its recorded address until it is no longer live, within the command's own time limit. They open no
  stream (§13.1). `down` and `sleep` share a 180-second command deadline, polling every two seconds; at the
  deadline they name seats still running and exit 0. `down` skips this wait when the team is halted because `halt`
  performs its own wait.
- **Claude's exit dialog.** `/exit` with background work running shows a dialog and sends no event (§2,
  2026-12-26). So the command reads a stopped seat's screen at once and every 5 seconds after its `/exit`, and the
  loop reads it when the seat is still live `STOP_GRACE_S` after the `/exit`; each reads with `Terminals.read` at the recorded address, and `exit_dialog` decides from the plain text. The answer
  goes with `Terminals.keys` to the same address, with today's choices: a forced stop (`halt`, an asked stop) takes
  "Exit and stop tasks"; any other stop takes "Stay" and holds the seat for its background work. The digit alone
  chooses and confirms its row in Claude Code 2.1.328 (§2, 2026-12-27), so Enter or Esc follows only when the dialog
  is still shown after the digit: Enter with the ❯ on the chosen row, otherwise Esc. A seat with no recorded
  address is never read or sent to. The loop's late-dialog check attempts one initial probe per `stopping_at`
  value, recording that value before reading even if the read fails. If the probe finds a dialog, confirmation
  and answer selection can read the screen again.
- **What retires:** every herdr `agent_read` and `agent_send_keys` in `confirm_exit` and in `halt`. `down --close`,
  which closes the herdr workspace, goes to step 6.

### 15.5 `halt`, the forced stop and the kill after a wait

- **`halt`** writes `HALTED`, runs `down` as a forced stop, answers the exit dialog as 15.4 says, and after
  `--grace` seconds interrupts a seat still working (`Terminals.interrupt`) and sends `/exit` again.
- **The kill after a wait.** A seat still live after `--wait` seconds is ended with `Terminals.kill` at its recorded
  address, and the kill is recorded as a new stop, already answered, with `stop_reason` `killed`. A halt is Bob's "shut it down and keep it down", so it does
  not leave a seat running for a person. The halt then says which seats it killed. If `--wait` is shorter than
  `--grace`, the kill takes precedence. After attempting kills, halt polls for up to 15 seconds, at five-second
  intervals; if a seat remains live it names the seat and exits 1.
- **Then** it removes the build output of each zone folder no process is working in, as now, and exits 0 when every
  seat has ended.
- **The step 4 bridge** (§13.2, "`halt` on a seat in hc, until step 5") is replaced by this piece.

### 15.6 Seats and the loop as the core sees them

- **A seat's run ends with the core.** When the core stops (`hc_core.stop`, a crash, a reboot), every terminal in it
  ends. The loop's next `list` finds no live terminal at a recorded address; it ends that run in the seat's record
  with `end_reason` `lost` (§13.7), and the seat is absent. A lost event, a refreshed list missing the recorded
  address, or a start that finds the last run gone records the loss. A normally finished run retains its exit code
  with no end reason; a new run clears the end reason. This field is separate from halt's `stop_reason` `killed`.
  When an end reason is present, the run-end log line includes it, preserving the reason in the log after a new run.
- **Terminal fake at core stop.** `FakeTerminals.stop()` ends its open event streams before finishing its live
  terminals with reason `lost`; each ended stream can drain events already queued but receives no later events.
  `FakeTerminals.stop()` alone leaves the fake reachable. `FakeTerminals.down()` also marks it unreachable, so
  calls reaching the core raise `TerminalError` `core_unreachable` until `restart()`, which stops the fake, clears
  its terminals and screens and the down state, and preserves its address counter. `FakeHcCore` can be given a
  mapping from session to `StoppableTerminals` (a `down()` and `restart()` protocol, implemented by
  `FakeTerminals`): stopping a mapped session calls its `down()`, and ensuring a session this core stopped calls
  its `restart()`. Ensuring a session not previously stopped by this core leaves its mapped terminals untouched;
  without a mapping the fake core only tracks running sessions. The terminals
  contracts exercise stop and restart on the fake and a private real hc, including stream end, address non-reuse,
  `list` and `get` reporting `core_unreachable` while stopped, and a new live terminal after ensure.
- **Nothing is started again by the loop for being lost.** An absent seat starts as any absent seat does: a standing
  seat when `up` or the reboot return (15.7) starts it, a lane when mail reaches it, with its seat resume.

### 15.7 Back after a reboot

- **One command** (§8 item 4): `dan up --if-was-up --resume`. It does nothing when the team was not up, or is down
  or halted. Otherwise it is `up --resume`: the core, the standing seats resumed where they left off, and the loop.
- **Run at login, without Bob.** `ccdan init` writes two per-user launchd agents in the user LaunchAgents folder:
  `com.codeteam.dan.<manifest-stem>.login` uses `RunAtLoad` to run `codeteam2 up <manifest> --resume --if-was-up`,
  and `com.codeteam.dan.<manifest-stem>.minute` uses `StartInterval` 60 to run `codeteam2 ensure-loop <manifest>`.
  Init loads neither; launchd loads them at the next login. `codeteam teardown` unloads each agent before removing its
  plist and reports `<label>: still loaded` if unloading does not succeed. The herdr plugin's startup hook no longer
  brings a team back. On a v2 team, v1's `codeteam wake` stands aside and runs nothing; its plan names the minute
  agent instead.
- **At a team's cutover to 2.x** `ccdan init` writes both agents and they are loaded before v1's wake stands aside,
  so the team is never without a minute `ensure-loop` runner.
- **What retires:** runtime's cron line that runs `codeteam2 ensure-loop` every minute, once the launchd agents
  are published, so the minute agent is the one runner. The watchdog retains its missing or stale heartbeat notice;
  it calls `ensure-loop` for repair only when that team's minute agent is not loaded in launchd. A plist written by
  init but not yet loaded does not suppress the watchdog's repair.
- **`ensure-loop`** (each minute) does what it does now, on hc: when the team is up, not down and not halted, it
  ensures the core and that the loop is alive (15.2). It starts no seat, and refuses a halted team.
- **Shared launchd helpers.** `dan.model.agent_label.agent_label(manifest, kind)` returns
  `com.codeteam.dan.<manifest-stem>.<kind>`; the former `dan.runtime.init.agent_label` duplicate has been removed.
  `dan.model.launchd_job.launchd_job` builds a job dictionary from a label,
  arguments and home: its PATH joins optional leading entries, `/opt/homebrew/bin`, `<home>/.local/bin` and an optional
  tail (default `/usr/bin:/bin:/usr/sbin:/sbin`); it also accepts environment variables and additional job keys.
  The default `ProcessType` is `Interactive`. `RuntimePorts` requires a home path and a launchd port.

### 15.8 Tests

- **Unit tests** for each piece's own logic, with the fakes of the terminals port and of `hc_core`.
- **Contract rows** for the new calls, `hc_core.ensure` and `stop`, against the fake and a real hc in a private
  session, beside the terminals suite.
- **One end-to-end test**, on a throwaway team in a private hc session with the status agents of §6 step 1 (no
  model): `up` starts the standing seats and the loop in hc; `down` ends the seats; `halt` with a seat that will not exit
  kills it after `--wait`; `hc_core.stop` then `up --if-was-up --resume` brings the standing seats and the loop
  back, with each lost run ended in its record. The old herdr restart smoke and its child-entry import check have
  been removed with the plugin startup hook.
- **The fakes split as the core does.** The terminals fake models a core stop (`FakeTerminals.stop`, §15.6);
  `FakeHcCore` records `ensure` and `stop`, and reaches terminals only through the mapping it is given.
- **Seen once, not a test.** The step 5 lead halts one real seat with a background shell running, in a scratch
  session, and hands back the exit dialog's screen, the keys sent and the events after them. The designer records
  them in §2.

### 15.9 Done

1. The pieces of §15.1 to §15.7, their unit tests, the contract rows and the end-to-end test are on `develop-2.x`,
   and the team's check proves them.
2. No Dan command starts, stops, halts or brings back a team through the herdr server or the panes port. Bob's view
   (step 6) is the one exception.
3. What §15.2 and §15.4 retire is deleted, each confirmed by its lane first (§7).
4. The observation of §15.8 is recorded in §2.


### 15.10 Gaps against 1.x (loop parity inventory, Orc #15104)

Bob's priority is replacing 1.x operationally (creator #15041). Land's loop half of the parity inventory found these
gaps. Each one either closes here or stands for the reason given.

**Build status.** Squash `qonxvoxmtoozrtokuvzywlytwtwuzzwk` builds the terminal identity guard, the restart
 deadline and the refusal, rebase, age and parked patrol lines. Squash `ozsmrmvovlnwqqznzytwprvkouvlppop` brings gone and finished terminals into line with item 1: neither is running or named as an unknown owner. The waiting-review requests in item 4 are not part of those squashes. The remaining items have their own orders; an item counts as closed when its order lands on `develop-2.x`.
1. **Stop, halt and down check identity before acting.** Before any key, `/exit`, interrupt or kill, the loop reads
   the terminal at the recorded address (`Terminals.get`). It acts only when the terminal's labels name this team and
   this seat.
   - A terminal that is gone is not running: nothing is touched and nothing is named. A seat's recorded address is
     not cleared on a clean exit, so a gone terminal is the normal state of a stopped seat (Orc #15480).
   - A live terminal labelled for another seat or team is not touched. The command names it as an unknown owner, as
     1.x named only a live foreign process, and goes on with the other seats.
   - `halt` exits 1 when such a live foreign terminal remains, and never for a gone one.
   - The kill after a wait (15.5) stands. 1.x killed nothing, and 2.x kills only a terminal it has confirmed is
     its own.
2. **1.x handoffs carry over at cutover** (Bob, 2026-12-28, question `cutover-handoff-carry`, option A; ADR 2029
   amendment 1). When `ccdan init` takes a 1.x team onto 2.x, it reads each seat's `ledger/reports/handoff.md`. It
   writes the file once through the handoff verb's store, `ledger/handoffs/<seat>.md`, unless that seat already has
   a 2.x handoff. Init considers the team's seats and lanes, silently skips missing files, and checks for an existing
   handoff before reading an old file. It opens team memory only when a source exists, stamps a carried handoff with
   the current UTC time, and prints `handoff carried: <seat>: <source>`. A seat's own handoff store does not depend on
   `[memory.policy]`. An error during a seat's lookup or write prints `handoff not carried: <seat>: <error>`, init
   checks the remaining seats, then refuses the team (non-zero exit), and `check-team` refuses a team whose seats
   cannot read their handoffs (ADR 2029 amendment 2). Before carrying any handoff, init checks readability for every
   seat with an existing old source; if any is refused, it names each seat and reason and carries none. Init passes
   its session's bound `handoff_readable` function to `carry_team_handoffs`, which calls it with the team manifest
   path and seat. `check-team` reports a readability result for orc and each assistant and lane, naming the reason for
   a refusal. The old files
   are unchanged.
   After the import, 2.x uses only its own records: nothing reads the old path again for a seat with a handoff, and
   there is no 1.x reader or fallback. The trial (§16.7) checks both.
3. **`restart-when-safe` keeps 1.x's one-hour deadline.** A marked seat that is never idle restarts at its first turn
   end one hour after the mark, even with mail queued or background work running. This is 1.x's
   `_RESTART_DEADLINE_S = 3600`, so a busy seat cannot keep an old binary forever.
4. **Patrol keeps 1.x's lines:**
   - each reviewer gets a REQUEST for its waiting reviews at 2, 4, 8, 16 and 32 hours, as 1.x sends them. In 1.x a review joins the list after `REVIEW_WAIT_H` = 2 h
       (`lib/dan/patrol/review_waits.py:10`) and is asked then, and again at `STEPS_H` (4, 8, 16, 32;
       `lib/dan/policy/review_requests.py:5`).
     - In 2.x the review wait is a squash waiting for Kong's approval.
     - Land exposes, through its approvals interface, each squash out and not yet approved at its commit. It gives
       the zone, the change ID, the reviewer (the guard seat) and the time the squash was made.
     - Patrol reads only that interface, and never land's files (house rule 2).
     - Land's interface is part of this item's build.
   - the queue runner's landing refusals are reported;
   - rebased requests, request ages and parked lines are reported.

   These are ported as 1.x has them, through the terminals port, and nothing is read from a screen.

5. **At cutover, launch lines are regenerated** (runtime parity inventory, Orc #15142). `ccdan init` rewrites every
   seat's launch script with 2.x's `launch_line`. The status line then gets the team folder as its one positional
   argument (`codeteam-statusline '<team folder>'`). No launch line keeps the 1.x `questions.md` argument, and the
   2.x status line accepts no old form (ADR 2029).
   - Open questions need no carrying: both 2.x memory backends keep them in `team/questions.md`, the file 1.x writes.

**Decided, standing: no build.**
6. **The Herdr-app view** is step 6, a switch criterion (Bob, 2026-12-28, question `replacement-order`, option A;
   §6 and §16).
7. **No backup push to `refs/backup/*`.** Bob retired it (SPEC v5.5 §25 step 3, ADR 2045). This is not a gap.
8. **The disk alarm is log-only.** Disk is not a seat's job (rules, "Disk space is not your job"), so the creator
   NOTE stays retired.
9. **Reboot recovery and keep-alive** come from the launchd agents of 15.7, which replace the herdr startup hook and
   v1 cron.
10. **Mail goes to the hc terminal (§13).** MootPush is not part of 2.0.
11. **No `ccdan` binary yet.** Teams run on `codeteam` and `codeteam2` in both trees, so replacing 1.x needs no
    new name. The `ccdan` launcher the charter names comes with the candidate release (step 10). The candidate's
    qualification and publication are a switch criterion (§6); the `ccdan` name on its own is not.
12. **The docs seat's waiting status line and status's TYPING note** are display only and do not come back.


## 16. Bob's view: the Herdr app (step 6)

Bob ruled on 2026-12-28 that the Herdr view is next and is a switch criterion (§6). Since step 2, every seat
terminal has been started with `herdr.space` (the team) and `herdr.tab` (its tab by `tab_of`, §12.1)
(`lib/dan/seat/start_seat.py`), and the loop's own terminal has carried `herdr.tab = Team`. The app shows a labelled
terminal in that space and tab, and makes a space or tab for an id it does not know, with no name of its own
(§5). Step 6 makes that view one Bob can use: each team in one named space, its seats in the named tabs of §12.1, the
same after a restart or a reboot, and `down --close` emptying the space. No new runner is added: hc and the labels
carry the view, and the herdr server plays no part.

Each piece below is ordered on its own. 16.1 comes first; 16.2 and 16.3 then run side by side; 16.6 is the proof.

### 16.1 The app port (shared)

- **What.** A port `lib/dan/ports/herdr_app.py`, `HerdrApp`, with three calls:
  - `available() -> bool`: whether the app's command is installed. It does not ask the window: no window or a hung
    one shows as a `HerdrAppError` on a rename;
  - `name_space(space_id, name)`;
  - `name_tab(space_id, tab_id, name)`.
- **The adapter** `lib/dan/adapters/herdr_app.py` runs `herdr-app do space.rename` and the matching tab command
  (`~/devlop/3rdParty/herdr-app/defaults/AGENTS.md`). Each call is bounded by a deadline. A failure is raised as
  `HerdrAppError` with the command's message. A rename that raises means the name is not confirmed, not that it was
  not given: a hung window can take it when it resumes. Naming is idempotent, so naming again is safe. The adapter
  starts no app and opens no window.
- **The fake** `lib/dan/fakes/herdr_app.py` records calls, including refused naming attempts. Tests register valid ids with `know_space` and `know_tab`; an unknown id raises `HerdrAppUnknown`, a `HerdrAppError`. The adapter raises that subtype only when the app's error exactly matches `no space` or `no tab` followed by the requested id encoded with `json.dumps`. That encoding escapes non-ASCII characters, so an app error containing the literal non-ASCII id instead raises plain `HerdrAppError`.
- **The contract suite** `lib/dan/contracts/integration/test_herdr_app.py` runs against the fake and a scripted command adapter. It checks each
  failure's error type (`HerdrAppError`, `HerdrAppUnknown`), never its message text. App-error, window-error and hung
  rows run only on these fake and scripted legs. Those legs use generated UUID-based ids; the opt-in real leg takes
  existing scratch ids from `HERDR_APP_REAL_IDS=<space>,<tab>` and is skipped when that variable is absent. Against the
  real app it runs only in 16.6's observation, never in a test run, because a test must not change the screen of the app Bob is using
  (the rule "Never the running core", §5, applied to the app).
- **Done when:** port, adapter, fake and suite are on `develop-2.x`, and the suite passes against the fake.

### 16.2 Naming the space and tabs (loop)

- **When.** `up`, `restart` and a seat's start (§15.3) name the team's space after its terminals are running: the
  space is named for the team (its product name), and each tab in use is named from the `Tab` enum (`Orc`, `Leads`,
  `Staff`, `Team`). The ids stay what the labels already carry, so a name never moves a terminal.
- **Tab ids carry the team** (Orc #15978). Two teams on one machine must never share a tab. The `herdr.tab` label is
  `<team>.<tab>` (for example `dan-2x.Leads`), not the bare tab name, and `name_tab` gives it the bare name. The one
  home of that form is `dan.manifest.tab_label`; seat start and the loop's own terminal take the label from it and
  never build it themselves (house rule 1). The display name stays `Leads`.
- **Through the scheduler's ports.** `SchedulerPorts` has a required `herdr_app: HerdrApp` (16.1). The program wires
  the real adapter (`HerdrAppCommand`), and the loop's tests pass the fake (`FakeHerdrApp`). The loop reaches the app
  only through this port (house rule 2). Each tab is named with its bare `tab_of` key (a lane's tab with the lane's
  key), while its `herdr.tab` label keeps the team prefix.
- **The loop's own terminal** carries `herdr.space` (the team) and `herdr.tab` from `tab_label(team, Team)`, so it sits
  in the team's `Team` tab like any seat (§15.2).
- **On each tick**, the loop names the space and every tab in use that this runtime has not yet named, including Team.
  It forgets tabs that go out of use and names them again if they return. `up` and seat start also name immediately.
- **An id the app does not know yet** is retried on ticks for 60 seconds from its first unknown answer, then logged
  once and given up. An unknown space stops the pass and, after its deadline, stops tick naming until an explicit
  naming pass. An unknown tab does not stop other tabs. Any other `HerdrAppError` (no window, a hung window) is
  retried on ticks the same way, within the same 60 seconds per space or tab (`HERDR_NAME_DEADLINE_S`): a failed
  space stops that pass before its tabs, and each space or tab is logged once, when its deadline passes, not on each
  failed pass. A window opened after `up` still gets its names. An explicit naming pass can try again.
- **Never a stop.** A missing app (`available()` false) is logged once when detected; a naming `HerdrAppError` is logged once when its deadline passes. The team starts anyway. The view is for Bob; it never gates a seat.
- **After a reboot** (§15.7), hc keeps each terminal's address and labels, so the seats come back in the same space
  and tabs. The loop names them again at the restart.
- **Retired here.** The loop's herdr-server placement for the team (`scheduler/runtime_workspace.py`'s tab rename,
  program `session.py`'s `_workspace`, and the `workspace` and `tab_id` records) has no caller once the space is named
  through the app port. Each is deleted when its lane confirms it has no caller (§7). Anything still called stays
  until step 9. The Panes port has dropped `workspace_create`, `workspace_close`, `tabs`, `tab_create` and `tab_rename`; `workspaces()` remains for its callers. The scheduler's workspace lookup remains for status.
- **Done when:** on `develop-2.x` with unit tests against the terminals and app fakes.

### 16.3 `down --close` (loop)

- `down --close` stops the team as `down` does (§15.4). It then removes every terminal of the team that has finished
  (`Terminals.rm`), so the app has nothing left to show in the team's space. It retires the herdr workspace close
  that §15.4 left for this step.
- A terminal still running after `down`'s wait is not removed. It is named, as `down` names it.
- **The loop's own terminal** (§15.2) is treated like any other: removed if it has finished, and named as still
  running if it is live. `down` does not end the loop, so after `down --close` the team's space holds at most the
  loop's terminal (Orc #15811, option (a); ending the loop on `down` would be a separate scheduler change).
- **Done when:** on `develop-2.x` with unit tests against the terminals fake.

### 16.4 What step 6 leaves out

- **Mail and holds in the app** (§13.6, loop's question 6) are not shown in step 6. The status line and the deck show
  them. Showing them in the app is a later item, and not a switch criterion.
- **The plugin's focus lookups** (`focused_agent`, `focused_workspace_label`) are not needed for the view. They stay
  until step 9, after the switch, and nothing new calls them.
- **Other machines' spaces** are step 7's, after the switch.

### 16.5 Tests

- Unit tests for 16.2 and 16.3, with the terminals and app fakes.
- The app contract suite against the fake (16.1).
- No test starts the Herdr app or names a space in it.

### 16.6 Done

1. 16.1 to 16.3 are on `develop-2.x`, and the team's check proves them.
2. **Seen once, in the app** (the step 6 lead, as §11.5 and §13.6 did). Use a scratch team on its own `HC_SESSION`,
   never a live team, with the Herdr app open. The lead runs `up` and records four things:
   - one space named for the scratch team;
   - its seats in tabs named `Orc`, `Leads`, `Staff` and `Team`, as `tab_of` gives them;
   - after a `restart`, the same space and tabs;
   - with a second scratch team up on the same machine, each team's seats only in its own space and tabs;
   - after `down --close`, a space holding nothing but the loop's terminal, if the loop is still running (§16.3).

   The lead also runs the app contract suite against the real app once, and records the result in §2. Then it
   removes the scratch team.
3. What 16.2 and 16.3 retire is deleted, each confirmed by its lane first (§7).

### 16.7 The 30-minute operational trial (a switch criterion)

- **What.** One team runs on Dan 2.x for 30 minutes of real work, with its 1.x handoffs imported once by
  `ccdan init` (§15.10 item 2). Its seats take mail, take turns, restart and land through the usual flow.
- **What it proves:**
  - **lifecycle:** `up`, a seat restart, `down` and `halt` work;
  - **view:** the team shows in Bob's Herdr space and tabs (§16.6);
  - **handoff continuity:** each seat's first turn reads its imported handoff from `ledger/handoffs/<seat>.md`;
  - **independence from 1.x files:** nothing in the team opens a 1.x file after the import. This is checked by
    moving each `ledger/reports/handoff.md` aside before the trial and seeing nothing fail or look for it.
- **Who.** Orc runs it on a team Bob names, once criteria 1 and 2 of §6 hold; candidate qualification (criterion 4) follows it. It records the result in §2 and
  reports readiness against the four criteria. A failed trial is a finding for the lane that owns the failing piece,
  and the trial runs again once the fix lands.

## 17. Native Codex seats on hc (step 7)

Bob approved native Codex as a primary harness and a prerequisite for 2.x replacing 1.x (creator #18852, work order
`team-dan2x/creator/dan2x-native-codex.md`; ADR 2081). The contract is Dan 1.x's SPEC v5.5 §33 (ADRs 0197 with its
amendments, 0240, 0244, 0245), carried onto 2.x's seat start, run record and readers. Where this section and §33
differ, this section governs 2.x. GPT models reached through Claude Code do not meet it. Director-Dan2x owns delivery,
Designer-Dan2x this contract with Dan 1.2.x, Orc-Dan2x execution and the first demonstration. A Claude team is
unchanged by anything here.

### 17.1 Team and seat selection

- A seat runs on Codex when its manifest entry says `harness = "codex"`; a team-level `harness = "codex"` sets every
  seat of a team that names none. The default is `claude`. A Codex-only team names it at the team level.
- `install.toml`'s `[harness] codex = true` is required before any Codex seat starts; otherwise init refuses, naming
  the managed Codex seats. This check also runs on a dry run, before init writes anything.

### 17.2 Launch, model and effort

- **The launch line** is §33 step 1's, written into the seat's launch script by `Team.write_launch_script` in place of
  the Claude line: the Codex binary from the install record, `install.toml`'s `[codex] path` (an absolute path, never an alias or
  wrapper), with the version it was checked at in `[codex] version`; the table sits beside `[codex.hooks_sha256]`,
  and `[harness] codex` stays a boolean. 1.2's `[harness.codex]` table is not read,
  `-C <launch folder> -p <checked profile snapshot> -m <model> -s danger-full-access -a never`, with the team's own
  `CODEX_HOME` exported: `<team folder>/codex-home`, the one folder init writes (profiles, approval profile, plugin,
  agents, MCP servers) and every launch and reader uses (Kong #20200). The script is started under hc exactly as a Claude seat's is.
  - **Which folder is which** (Coord-loop #20370). `-C` (and grok's `--cwd`) is the seat's launch folder, where
    it works: a lane seat's worktree. The seat's `.thread.json` and session directory live in its seat home
    (`workcrews/<lane>` for a lane seat), not in the launch folder. `CODEX_HOME` is neither: it is the team's
    `<team folder>/codex-home`, shared by the team's Codex seats. On start, the scheduler records the resolved
    harness and the launch target's session directory in the seat's state, so transcript readers can select the Codex
    source and locate its thread record.
  - The Codex launch script prepends Dan's `lib` directory to the seat's `PYTHONPATH`, preserving a nonempty existing
    seat value after it.
- **The profile and policy** follow §33 step 1: the host policy `~/.codeteam/codex-launch-policy.toml`, the team's
  `config.toml` allowlist, the hashed read-only profile snapshot re-checked just before start, never a direct login or
  another provider. The policy file has the team config's shape, `model_provider` plus one
  `[model_providers.<name>]` table, and the launch check compares the two key for key (1.2 pilot, shared #64959).
  The team `config.toml` allowlist also admits the `[marketplaces.dan-<team>]` table that
  `codex plugin marketplace add` writes, and the `features` and `agents` keys Codex writes (1.2 pilot G8).
  The seats adapter selects the snapshot from `<team folder>/codex-home/profiles/`: exactly one filename must match
  `dan-<team>-<seat>-<64 lowercase hex digits>.toml`. No match refuses with `profile-missing`; more than one refuses
  with `profile-ambiguous`. The launch check reads the snapshot, team config, host policy and highest numeric installed
  plugin version's hooks file; it checks the host process environment and requires `-p` to name that snapshot.
- **A refused launch starts nothing** and never falls back to Claude.
- **`validate_launch`** accepts `-p` for Codex only when it names that checked snapshot; every other `-p`, `-c` or
  `--config` stays refused.
- **Effort.** The seat profile's allowlist gains one key, `model_reasoning_effort`, whose value is the resolver's
  effort for the seat (SPEC-model-routing). This closes §33's open gap (the allowlist refused an effort key); the same
  change is proposed to Dan 1.2.x.
- **Role text** goes in the profile's `developer_instructions`; crew agents are TOML files in the team's
  `$CODEX_HOME/agents/` (§33 step 2).

### 17.3 Mail, resume and handoffs

- **Delivery** is §33 step 7's: `codex queue --thread <thread id> --message <text>`, which also wakes an idle thread.
  Typing into the pane through hc is the fallback, and each fallback writes a fault line.
  - **Typed sends to a Codex seat** (the fallback and the bare `/compact`; Coord-loop #19997, from 1.2.x's pilot
    2cabde247): text is typed only when hc's status is at input and the Codex screen reader knows the screen and shows the
    composer visible, focused and empty; then the text, about 1 s, and one Enter (Orc-Dan #20036: 1.2 lost text typed
    on idle status before Codex drew its composer). The send is two hc calls (shared #20125): `Terminals.type_text(terminal, text, machine=None)`
    (hc keys, no Enter), the gap slept through `ports.clock`, then `keys(terminal, ['enter'])`. Neither returns
    `started`; the turn's start is taken only from hc status or events after the Enter, and the screen is not read
    back for the text. When no turn
    follows, the seat is held with one fault line and the text is never redelivered or retyped (a retype is what
    lost and doubled text in 1.2.x). The typed message stays delivered while the seat's no-turn episode holds later
    mail. A type error before submission holds the message with the error; an Enter error is treated as an unconfirmed
    turn. A working or reconnecting screen is not a ready composer. Claude seats keep §13.4's redeliver.
  The mail store, holds and
  the delivery record (§13.4, §13.7) are unchanged; the delivery record names the path used.
- **The first prompt** is the same text a Claude seat gets, passed as Codex's initial prompt, but it carries no mail:
  a Codex seat's mail waits in the queue until its `.thread.json` is written, then goes by `codex queue` (1.2 pilot,
  loop #64958; G4). §13.4's first-prompt rule (ADR 2077) therefore does not apply to a Codex start.
- **Resume** is `codex resume <thread id>` with the same flags, the thread taken from the seat's `.thread.json`
  record (ADR 0244). A seat with no thread record starts fresh. A present record without a nonempty string
  `thread_id` refuses the launch.
- **Delivery implementation.** The Codex delivery path waits when the thread record is missing, malformed, has no
  nonempty thread ID, or predates the current start. If the queue transport is absent, declines the message or refuses
  it, the scheduler logs the fault and types through hc; the delivery record identifies `codex queue` or `hc`. A bare
  runtime `/compact` goes through hc rather than the queue. Delivery and first-prompt branches use the seat's resolved
  `Session.harness`; a session without an explicit harness defaults to Claude.
- **Handoffs** use the same verb and store (§10.8.3); the first prompt names `handoff --read` as for Claude.

### 17.4 Reading turns and status

- **Status** comes from hc (`app: codex`, its states and blocked kinds), as for Claude.
- **Turns** are read with `read_codex_turn` from the rollout the thread record points to, wherever 2.x reads a
  Claude transcript: the first-prompt answer, the context check, the handoff check, cost and quota (§33 steps 9-10).
  A timestamped `turn_aborted` event marks the turn's end and clears its answer time; an abort without a usable
  timestamp does not change either time.
- **Approval prompts** are Codex's pane views, read by Screen readers for Codex (§33 step 7's patterns). Dan decides
  and presses keys as for Claude.
- **An unknown screen holds mail on a Codex seat** (loop inventory 3b). Until Codex's detectors are proven, any
  screen the readers do not recognise holds delivery, so mail is never typed into a Codex approval or trust prompt.
  A Claude seat keeps today's rule. The Codex 0.179.0 reader recognises an empty input box and its approval prompt;
  it leaves a hook-trust prompt unanswered and logs it once per episode. When confirming a No, the scheduler reads the
  whole Codex screen and sends Enter only if the Codex cursor is on the No row; it never sends Escape for confirmation.
  Selecting a Codex seat without a supplied Codex screen reader raises an error rather than using the Claude reader.
- **Features that read a transcript** (API-error retry, model switch, idle refresh, redelivery, the dead-helper check)
  read Codex's rollout through `read_codex_turn` (loop inventory 4b-4d). One with no Codex form yet is off for Codex
  seats and named in the seat's run record, never run against a Claude path. A missing thread record, rollout or
  timestamp does not fall back to a Claude transcript: the affected turn, answer or end checks are recorded as off
  until their data returns. Enqueue and typed-prompt checks, hung and dead-helper checks, background-task checks
  and agent checks are off for Codex seats. On an eligible Codex lane Stop, the disabled moot-note check is logged
  and `moot_note` is recorded once in that seat's `disabled_features`; recorder errors are logged and do not stop the
  hook. Claude Stop does not record this disabled feature.
- **Loop commands on a Codex seat** (Coord-loop #18893, from §33 step 7): the context refresh types a bare `/compact`
  into the pane, and state returns from the handoff and a queued resume line; `/seat-resume` and Dan's other slash
  commands go as mail naming the steps' file ("Do the steps of <file>"). The idle `/clear`, the model switch and the
  API-retry screen line are off for Codex seats, each with one log line, until this section names an equivalent;
  quota and API errors come from the rollout (§33 step 9).
- **Stop and halt** use Codex's own exit (`/exit`, then its confirm view if any) and its interrupt in place of
  Claude's exit dialog, both confirmed on the first demonstration (loop inventory 7a-7b).
- **Handoffs** on a Codex seat are written by the seat through the handoff verb; the Stop and SessionStart hook
  equivalents come through `codex-map.json` (loop inventory 6b).

### 17.5 Hooks, walls and MCP

- Hooks ship in the team plugin `ccdan@dan-<team>` through `codex-hook.py` and `share/claude-hooks/codex-map.json`
  (ADR 0244). The zone guard runs through that map. Writes Codex hooks cannot see (`write_stdin`, `shell_command`)
  are caught at the changed-paths check before a join. The map for Codex 0.179.0 routes SessionStart to the zone
  start guard and thread recorder, SubagentStart to the subagent guard, and PreToolUse for `Bash` and `apply_patch`
  to the zone and harness guards. Agent-spawn calls reach the effort guard; Bash also reaches provenance and the
  shell-loop guard. PostToolUse runs the context guard and records provenance for Bash and patches; Stop and
  SubagentStop run their zone guards, and SubagentStop also records reviews. The wrapper translates hook answers
  into Codex's event form. The thread recorder writes `.thread.json` only when SessionStart supplies a session ID,
  recording that ID, the Codex harness, source, and transcript path when supplied. If the session ID is missing,
  the recorder logs `codex-thread: missing session_id` and writes no record. If `CODETEAM_SESSION` is missing, the
  direct thread hook and the mapped wrapper for that hook print `codex-thread: CODETEAM_SESSION is missing` to stderr
  and exit successfully without writing a record.
- MCP servers (ccting, mootx01) are added to the team's `CODEX_HOME` (§33 step 6).

### 17.6 Trust

Dan 1.x's §33 step 11, written out for 2.x (runtime #18962). There is no installer; init does it.

1. **The approval run.** Once per team, and again whenever the installed plugin's hooks change, a person approves the
   plugin's hooks in one Codex session run in the team's `CODEX_HOME` (`<team folder>/codex-home`, §17.2) with the approval profile. While
   `[codex.hooks_sha256]` for the team is missing or stale, init prints that session's exact command line and stops
   before the landing entries; it does not open the session itself. The person runs it, and init's rerun does the copy
   below and records the hash. Codex
   records hook trust only from its own prompt; Dan never presses it and never uses `--dangerously-bypass-hook-trust`.
2. **The copy** (runtime, `init`): from that approval profile's bytes, init copies into the team's
   `$CODEX_HOME/config.toml` only:
   - the hook-trust tables `[hooks.state."ccdan@dan-<team>:…"]` for this team's plugin;
   - `[tui]`, when present.
   It also writes, with a TOML parser, one `[projects."<path>"]` table holding only `trust_level = "trusted"` for each
   path in the team's launch folders and nothing else. On an existing config, init removes `[projects]` entries outside
   that set, including separate seat-home entries, before writing the config. **The launch folders** are runtime's `launch_dirs`: the team
   root (the `--add-dir` folder, approved per folder like the rest and never by a global trust change; decision
   trial-trust-team-root, Orc #18276), the orc repo, and each assistant's and each lane's working folder. Every seat
   folder is one of these. The seat config check admits `[projects]` keys for exactly this set and refuses any other
   path. It refuses a team config holding
   another key under `[hooks]`, or a copy that would change any other setting.
3. **The hash** (runtime computes; written through shared's `install.toml` writer): the sha256 of
   `$CODEX_HOME/plugins/…/ccdan@dan-<team>/<version>/hooks/hooks.json`, taken from the highest numeric installed plugin
   version, computed in the same run as the copy. Because `install.toml` is host-wide (pilot G7), it is kept per team:
   `[codex.hooks_sha256]` with the team name as key. The writer creates the record and its parent when needed and keeps
   every other key.
4. **The launch check** hashes the same file again before each Codex start. A mismatch, or no hash for the team,
   refuses the launch with one fault line, `codex-trust-stale`, naming the approval step. A seat never starts into a
   trust prompt.
5. **A trust prompt in a seat's pane anyway** is never answered by loop: one fault line, `codex-trust-prompt`, and the
   seat's mail is held (§17.4).
6. **`.thread.json`** is written by hooks (`codex-thread.py` on SessionStart, ADR 0244); loop only reads it.

### 17.7 Demonstration and trial

1. **First demonstration** (Orc): one local Codex seat on an isolated team folder outside every live seat's tree,
   launched by Dan, receives one real request through Dan mail and replies through Dan. Recorded: the role, the
   revision, the request and reply ids, the native Codex process (its pid and command line), and every manual step.
   The evidence is shared with Dan 1.2.x.
2. **Then** §16.7's 30-minute trial on an isolated Codex-only team, before replacement: startup, imported handoffs,
   the Herdr view, real work through review, Make tests, zone publication and cleanup, landing, restart with mail
   continuity, shutdown and halt. The resulting candidate is qualified separately.
- No cloud agents, no production migration, no live switch. Cross-vendor helpers stay deferred.

### 17.8 What is verified, and how the walls hold

- **Verified locally:** hc reports Codex's status (§2: codex 0.163 under `--no-daemon`, idle and working seen
  2026-12-17); codex-cli 0.179.0 is installed; the rollout and turn readers are built in 1.x (ADR 0245). Nothing else
  here has run on 2.x. No native Codex mail has yet gone through Dan on either version.
- **From Dan 1.2's pilot, not yet run on 2.x** (Orc-Dan #18858 at 09eff2c8eb; Designer-Dan #18854): the launcher
  writes only a Claude script (G1); nothing reads the host policy (G2); first-prompt mail would be lost (G4); resume
  needs the Codex thread id (G5); the install record is host-wide, so `[harness] codex` is per host, not per team
  (G7); the allowlist lacked the marketplace, features and agents entries (G8).
- **How hooks, path restrictions and approvals stay enforced:**
  - **Hooks:** the team plugin carries Dan's hooks through `codex-map.json`; trust is approved once by a person in
    init's approval run and pinned by `hooks_sha256`. A changed hooks file refuses the launch. The bypass flag is never
    used.
  - **Paths:** the zone guard runs as a PreToolUse hook through the map. What Codex hooks cannot see (`write_stdin`,
    `shell_command` writes) is caught by the PATH shims and by the changed-paths check before a join, so a write
    outside the walls never lands.
  - **Approvals:** `-a never` hands every tool decision to Dan's hooks; Codex's own approval prompts that still appear
    (trust, login) are read by the Screen readers and are refusals to fix, never keys to press automatically.

### 17.9 Native agy and Grok seats

Bob, creator #20000 (2026-12-29), for Dan 1.2 and 2.x: native agy and Grok drivers start now, beside native Codex.
ADR 2083. Shared wording with Dan 1.x (Orc-Dan #65779). Init checks each managed non-Claude seat's harness approval
before writing, including on a dry run; missing approvals are reported by harness with the affected seats.

1. **Harness values.** A seat's or team's `harness` is one of `claude`, `codex`, `agy`, `grok`; any other value is
   refused at init, naming the seat. `install.toml` gains `[agy]` and `[grok]` tables beside `[codex]`: `path` (the
   real executable, never a link, alias or wrapper) and `version`; `[grok]` also holds `models`, the installed CLI's
   model list read at init (SPEC-model-routing rule 1). `[harness] agy` and `[harness] grok` are booleans, as `codex`. The harness switches Dan
   acts on are `claude_code`, `codex`, `agy` and `grok`; `install_record` returns them as named fields (`agy_path`,
   `agy_version`, `grok_path`, `grok_version`, `grok_models` beside Codex's) and still passes every boolean
   `[harness]` key through in its raw dict, where no caller acts on any other key (shared #20137). ADR 0140's
   `grok_build` is never read into a named field, as 1.2's `[harness.codex]` is not. The install-record reader lives
   in `dan.manifest.install_record`; its program paths must be absolute and its Grok model list contains nonblank strings.
2. **Launch lines.** Written by `Team.write_launch_script` and started under hc as any seat:
   - agy: `<path> --model <model> --effort <effort> --add-dir <launch dir>...`, the model one of the eight agy models
     (SPEC-model-routing rule 1), effort from the resolver;
   - grok: `<path> -m <model> --reasoning-effort <effort> --cwd <launch folder> --add-dir <launch dir>...
     --permission-mode default`, with Dan's walls given as `--allow`/`--deny` where the CLI supports them.
   - Never: agy's `--dangerously-skip-permissions`, grok's `--always-approve` or `--permission-mode
     bypassPermissions`. `validate_launch` refuses a line carrying any of them.
   - **The model is always explicit, and the reported model is checked after the first turn** (SPEC-model-routing
     rule 4c): another family stops the seat with a fault.
   - **One launch door** (shared #20117): every seat launch, of any harness, is checked through `dan.model`'s
     `check_launch`, which takes the harness; native agy and grok dispatch never call `validate_launch` directly.
3. **Walls.** Where the CLI runs Dan's hooks, the zone guard runs as for Codex (§17.5). Where it does not, the PATH
   shims and the changed-paths check before a join hold the walls (§17.8), and the gap is listed in the run record.
   An approval prompt the CLI still shows is read as a refusal to fix, never answered by keys.
4. **Mail, resume and turns.** As §17.3 and §17.4: typed only when hc reports the seat at input and the screen is
   known, never retyped. Resume uses agy's `--conversation`/`--continue` and grok's `-r/--resume` with the id in the
   run record. A reader not yet built for a harness leaves its seats held, with one fault line, as Codex's were.
5. **Children.** A child stays in its seat's harness (SPEC-model-routing rule 4); under a Codex seat a Claude-model
   child runs as `claude -p` (rule 4a). Neither CLI documents a PreToolUse hook interface (help text, 2026-12-29), so hooks
   builds no tool-name recognition rows for agy or grok seats: their children are started and routed by Dan's driver
   only. A grok seat launches with `--no-subagents`; agy's in-CLI agents stay in agy on agy models (rule 4), and
   `--remote-agent` is never used. The hook passes every start it sees on an agy or grok seat, Claude-named ones
   included: on these seats rules 2 and 4 are enforced at `check_launch` for Dan's own starts and by the reported-model
   check (rule 4c) for the seat's turns, not by the hook. When either CLI documents hooks, its rows are added here first.
   For a recognised agent-start tool, the guard resolves the seat harness from the manifest; an unknown harness or an
   unreadable manifest denies the start and reports the seat and reason. With no configured or existing manifest it
   defaults to Claude.
6. **Unavailable.** A missing, non-executable or failing CLI is reported with its reason and starts nothing; there
   is no fallback to another harness (rule 4b). Shared's native CLI probe runs the configured executable's `--version`
   with the caller's deadline, 30 seconds when the caller gives none: a zero exit reports available, while a failed
   start, a nonzero exit or the deadline passing returns the driver name and a reason. This probe alone does not start
   a seat. The `claude -p` child launcher (item 7) takes its caller's deadline and passes it to the probe; hooks'
   Codex hook, which itself times out at 10 seconds, passes 8.
7. **Owners** (Orc #20002, #20042): shared (install record, route table and `validate_launch`); hooks (walls and
   shims); loop (the 2.x launch line and script, `lib/dan/team/team_launch_line.py` and `team_write_launch_script.py`,
   the Screen readers in `lib/dan/screen`, `program.py`, resume, mail and holds); runtime (the v1 side: `cmd_launch`,
   `regenerate_launch`, `resume_here` and init's install gate). The `claude -p` child of a Codex seat (model-routing
   rule 4a) is loop's: the Codex CLI asks for the child, hooks' `agent_effort_guard` sees that
   start and hands a Claude-model start under a Codex seat to loop's launcher, `lib/dan/team/team_claude_child.py`,
   which runs `check_launch` with harness `claude`, the model check (rule 2) and rule 4b. The landed launcher checks
   that its parent is a Codex seat, probes the configured Claude binary, and starts it detached in the supplied working
   folder as `claude -p --model <model> -- <prompt>`. It returns a child id and absolute report-file path without
   waiting; a refused model starts nothing, and an unavailable binary or failed spawn is logged and posted as a NOTE
   to the orchestrator. The guard still blocks the
   Codex-native start (exit 2), since no Claude model runs inside Codex; its message tells the agent that the child
   was started as `claude -p`, with the child's id and the file its report is written to, or, when the launcher
   refuses or `claude` is unavailable, that reason. The agent reads the report from that file. It is built alongside Codex
   and the Codex demo does not wait on it; until it lands a Codex seat starts no Claude child, and a Codex seat's need for one is reported as rule 4b says.
   Grok's `--allow`/`--deny` are not passed until a capture shows grok honours them; item 3's shims and the
   changed-paths check hold the walls meanwhile.
   - **Interface promise, `compose_team`** (`lib/dan/team/team_compose.py`, loop): `compose_team(session, legacy, *,
     files, clock, proc, env, home, log, seats_factory, probe_factory) -> Team` builds the Team for the bound v1 team
     `legacy` from the collaborators the program passes (house rule 3). It reads the install record through
     `install_record`; an unreadable record is kept in `TeamSettings` as its error, for the launch that needs it to
     report, and never raises here. It sets `team.proc`, `team.probe_factory` and `team.post` (the session's `post`
     bound to `legacy`), which `launch_claude_child` reads.
   - **Interface promise, `launch_claude_child`** (`lib/dan/team/team_claude_child.py`, loop): `launch_claude_child(team,
     parent_seat, model, prompt, cwd) -> ClaudeChildLaunch(started, child_id, report_file, reason)`. It refuses (answers
     `started=False` with the reason, never raises) a parent that is not a Codex seat of the team, or a launch
     `check_launch` or `validate_launch` refuses. It probes `claude` (item 6); an unavailable `claude` or a spawn that
     fails is logged, posted to the orchestrator as one NOTE and answered with the reason (rule 4b). Otherwise it spawns
     `claude -p --model <model> -- <prompt>` detached in `cwd` and returns at once with a new child id and the report
     file `<team dir>/claude-children/<id>.report`, which the child's output is written to.
8. **Verified:** only the CLIs' help text (2026-12-29). Nothing here has run under Dan.

