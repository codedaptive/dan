# SPEC

What this zone must do. Changes come from the user and the repo-orchestrator.

## The build queue (settled S-16, REQUEST #1189)

- Every test run (`make zone-test`, `make zone-test-one`) and every gated build (`swift`, `cargo`, `xcodebuild`) goes
  through one runner, `bin/codeteam-buildq`, which shares a CPU budget between five classes (`land`, `full`, `post`, `pre`,
  `dev`): each has a guaranteed share and may borrow what is idle up to its ceiling, round-robin by team inside a class.
  Ahead of the classes, a team with work waiting and nothing running starts one job, over the budget if need be (Bob,
  2026-11-17); an idle team keeps nothing back. The runner's heartbeat shows each team's running and waiting count.
  No load guard: load never holds a start (R-16). The swap guard holds dev starts when swap use exceeds `swap_max`
  (90% by default).
- A job is a file. A test run's submitter gets a ticket at once and waits in bounded steps (`zone-tool job submit`,
  `job wait`, `job status`), so a shell command can stop waiting while the job remains queued or running. A bounded
  submit wait that ends with the job still queued clears its `submitter` if it still names that process; killing the
  shell does not stop a run started by the runner. A gated build through `codeteam-slot` is a job file too, but it waits for its turn inside the caller's
  shell and then runs as that shell's child, as before the queue.
- The runner can die and come back at any time and settle every job from the files; no job runs twice.
- The queue never fails a build: when it is unavailable (any fault, no runner, or a hung runner), the build or test runs
  where it was asked, and says so. `codeteam-slot --always` is an exception: it never runs unqueued. Its own queue fault exits 7, a refused or bad call exits 2, and a passed deadline exits 4; each writes one stderr line beginning `ccdan slot:`. An exit 7 says whether ARGV started. Another exception: when the runner is not responding and a job is already running in the same
  worktree and port, a job submitted with --wait waits for it, up to --wait, and then runs where asked (exit 4, still queued, if --wait runs out first); without --wait it stays queued
  for the runner and says so (moot fact 23be531d, `codeteam-jj build queue fallback beside a running job`, Orc-Codeteam-jj
  2026-11-22). The fallback scans the queue outside its lock, so a job submitted after that scan and started by
  the runner before the lock is not seen: the fallback can start beside it, and both run in that worktree and port
  until one ends. The window for such a start is about one scan (~3 s), the mirror of the runner's own gap
  (Orc #13947). The live-queue runner starts through launchd outside the client's process tree,
  so killing a build's process tree cannot kill it.
- A repeat on unchanged code (the folder's files) is answered from its record without queueing.
- A type-check that could not run (its command exited 5, such as a full build queue or a cctao that could not start) is
  never reported as a code failure: zone-tool keeps no check result and exits 7 (COULD_NOT_RUN), from `job submit` and
  `zone-tool check` alike; 5 stays REFUSED.
- Interface: "Interface: what other zones may rely on" below. How the queue works: `build-queue.md`. Its decisions are 134-160 in
  `v2/DECISIONS.md`, and its acceptance results are in `v2/RESULTS.md` (Bob's orders #1243, point 3).

## Runtime for landing teams

A team with `[land] enabled = true` uses the v5.5 landing path; runtime reads no
`[land] v55` switch and uses no landing branch. `codeteam init` runs
`ensure-ccwuji` first among its landing setup commands. `check-team` checks the
`queue-run` and `validate-run` launchd runners, and `codeteam-start` enables
the land and validate labels, not recheck. `codeteam-start` invokes the landing tool from
`~/devlop/team-dan/design/dan`; `codeteam-move` copies that installation from the Mac, and the mail forwarder uses
its `teams/codeteam-jj.toml` when reporting a remote refusal to creator. Before invoking the metrics capture hook,
`codeteam-statusline` exports `CLAUDE_METRICS_DIR`: a non-empty existing value wins; otherwise it sets
`$HOME/.local/state/ccdan/statusline`.

For a landing provision plan, `init` accepts the repository checkout on the base branch or detached at the base
commit or an ancestor of it. When it is on the base, `init` switches it detached at the base tip; the dry run lists
that step without performing it. An already-detached accepted checkout is left where it is. Status omits the
landing team's base checkout from its detached-worktree warning when its HEAD is at the base or an ancestor.
Landing role text describes the design checkout as detached at the base tip; other teams' design checkout is described
as on the base. The Backporter's base push uses an explicit source and destination branch refspec.

Landing role templates are selected from `<stem>-v55-scripted.md` or
`<stem>-v55.md`, without a `-land.md` fallback; Perkins uses
`perkins-v55.md`. Branch audit keeps the base, integration, lane branches and
`zone/<zone>` branches according to the team's configuration; it does not keep
a landing branch as a team branch. The landing-team checkout refusal concerns
integration, not a landing branch. The runtime `push-up`, `integrate`,
`pull-down` and `promote` commands refuse a landing team and direct it to join
a request and squash its zone. `plan-check` checks landing-enabled teams; a team
without `[land] enabled` gets a nothing-checked message and exit 2. Other
nothing-checked errors, such as an invalid request record, also exit 2.

Runtime seat discovery names a team by its manifest's `product` when that is a
nonempty string, otherwise by the manifest file's stem, using
`dan.model.team_name`. The team's hc session is `dan-<product>`, derived by
`dan.model.team_session.team_session` from that team name; ambient `HC_SESSION`
does not select it. Seat terminal `herdr.space` and `herdr.tab` labels are formed by `dan.manifest.herdr_labels.herdr_labels(team, tab)`; the tab label uses `<team>.<tab>` via `dan.manifest.tab_label.tab_label`; `herdr.space` remains the bare team and the displayed tab name remains the bare tab value. Runtime's pane-based seat absence check lists all panes of the herdr session rather than a workspace placement; a matching seat label in another space of that session counts. Without an answering server or a listed pane for another seat of the team, the check has no answer. The scheduler's workspace lookup, retained for status, returns the id of the first Herdr workspace labelled with the team product, or None; it no longer creates a workspace or renames its first tab.

Runtime process identity reads birth, command and working directory through `ports.proc`. A recorded birth matches either the port's `seconds.micros` form exactly or an older `ps lstart` value parsed as UTC to the same second. A live pid whose birth cannot be read refuses as an owner probe failure; an unreadable command or working directory refuses as an unknown owner. A precise stop sends SIGTERM through the process port, waits for the process to disappear, and sends SIGKILL only if the platform provides it and the process remains; a signal `ProcessError` still leads to the gone wait. While settling a launching entry, a failed child lookup is reported and leaves that entry unchanged for the round.

Pane ownership probes process groups through `ports.proc.pgid`; a `ProcessError` becomes an owner-probe failure naming the pid. Watch finds its owning Claude session by walking up to eight ancestors through the process port's command and parent lookups; a blank or missing command does not stop the walk, but a `ProcessError` does. Resume's worktree occupancy check caches the non-None working directories returned by `ports.proc.cwds()`; if that listing raises `ProcessError`, it caches an empty list and reports no occupant.

Session liveness and resume's lane-process lookup use the process port's literal command-line substring search. Registry child discovery also uses the port. `RuntimePorts.kill` is bound to the process port's signal operation. Teardown stops a session only through its registry record with a precise identity, command and working-directory check; it never signals a process merely because its command contains the session id. It names and leaves a session without a live recorded owner, one whose stop is refused, or one still running, keeping the team home and affected worktrees. It considers the recorded working directory and the live working directories of the recorded pid and processes found by session id; if any live pid's working directory is unreadable, it keeps every created worktree. CodeGraph is unregistered only for worktrees being removed, and for `workcrews` only when no session is left. Sleep and teardown share the registry transaction that precisely stops a recorded process and marks it asleep once gone. When a session is found live without a live recorded pid, their message distinguishes a missing record, a dead pid, an asleep record and a record with no pid, and directs a person to stop it without a pattern kill. `codeteam sleep` exits 1 when the requested session is left running, including a refused or unsuccessful stop; it exits 0 when stopped, already dark, or self-sleeping, except that a self-sleeping session found live takes the live-session branch and exits 1.

`TeamPorts` requires an `env` field carrying the process environment; the program
supplies it rather than lower-level code reading the process environment itself.
The `dan.testing.team.team_inputs` test helper requires an explicit keyword
`env` and passes it to `TeamPorts` without a fallback.
The pure `dan.manifest.claude_config_folder(exports, env, home, cwd)` selects
`CLAUDE_CONFIG_DIR` from manifest exports when the key is present, otherwise from
`env`. A nonempty value is resolved against `cwd` (an absolute value remains
absolute); an empty or absent value selects `home/.claude`.
`dan.manifest.settings_files(seat_folder, config_folder, isolate, ignore_text)`
returns, in order, the seat's `.claude/settings.json`, its
`.claude/settings.local.json` unless the stripped ignore text is exactly `*`, and
the config folder's `settings.json` unless the seat is isolated. Both functions
use their inputs without reading files.

A Director assistant (`agent = "director"`) renders `roles/assistants/director.md`.
The common role values include `director`, the Director line for the orchestrator
and designer, and `decide_cmd`, `decisions_cmd` and `milestone_cmd`, which use
`codeteam2` with the team's manifest. During trust setup, init and launch, a
Director home's `CLAUDE.md` imports outside fenced blocks are checked against
`team/claude/rules`: the home is trusted, but external-include approval is
withheld and any earlier approval cleared if an import lies outside that folder
or cannot be resolved; otherwise it is approved. The Director seat performs the
check and writes the include flag.

The shared `Files.resolve` port raises `FileError` with errno `ELOOP` for a
symlink loop on both the local and fake adapters. A missing path is not an error.
`LocalFiles.lock(..., follow=False)` refuses a final symlink with `FileError`
(`ELOOP`), checking the entry when opening an existing lock and after creating a
new one. If the post-create check fails, it closes the descriptor and leaves any
created file in place. On Windows both creation and opening an existing lock use no-follow reparse-point handles: a link swapped in during creation does not create its target, and a reparse point swapped in while an existing lock is opened is refused with `ELOOP` without opening its target.

`codeteam-type-all` reads a herdr seat's pane before applying its dialog,
agent-view and draft checks. It does not type into an unreadable screen; it
waits and retries as for a busy seat. A terminal lookup failure, missing terminals
port for a recorded live address, or herdr agent-list failure leaves the affected
seat not reached with the reason. Recorded seats with no live address or an ended
terminal are omitted. A real run exits 1 if any seat remains unreached or is
refused; a dry run makes one pass and exits 0. The tool selects its screen checks by harness: Claude seats retain
those checks, while non-Claude seats, including Codex, are held and receive neither the command nor Escape. A harness
lookup error leaves the seat unreached with the error. `codeteam-continue` likewise holds non-Claude seats and never
sends them `continue`; an unknown harness skips the affected recorded team or individual herdr seat, while an
unmatched herdr name uses the team's default harness.

### Shared Codex seat interfaces

`dan.manifest.harness_of(manifest, seat)` selects the seat's harness, then the team's, defaulting to `claude`;
only `claude` and `codex` are accepted, and an unknown value raises `ValueError` naming the seat.
`codex_profile_stem(team, seat, profile)` returns `dan-<team>-<seat>-<sha256>` using the profile bytes.
`check_codex_launch` checks the host policy, environment, profile, team config, hooks hash and launch arguments; it
raises `CodexLaunchRefused`, a `ValueError` carrying the seat, reason and detail, on refusal. The profile must have
string developer instructions and enable only the team's plugin; its optional reasoning effort must match the
resolved effort. The launch must use one model flag and one separate `-p` naming the absolute hashed snapshot, with
no configuration overrides. `validate_launch` permits that `-p` only when its path equals the supplied snapshot.

`install_record_write(path=None, *, files, team, hooks_sha256)` creates the install record and parent as needed,
sets `[harness] codex = true` and the team's entry under `[codex.hooks_sha256]`, and preserves other keys and team
entries. An invalid TOML record or a required entry that is not a table raises `ValueError` naming the path.
`manifest_team_name(manifest, path)` returns the nonempty product string or the caller-supplied path's stem; it does
not read the file.

`CodexQueue.deliver(thread, text)` reports success as a boolean. `CodexQueueAdapter(proc, binary="codex")` runs
`codex queue --thread <thread> --message <text>` through the process port with a 30-second timeout, inheriting the
caller's environment; a process error or nonzero exit returns false. The caller supplies the team's `CODEX_HOME`.
`read_codex_turn(files, path, tail=400_000)` reads a bounded rollout tail and returns a `CodexTurn`, or `None` when
it cannot read the file. `read_codex_rollout(data)` parses rollout bytes into context, prompt time, error, model,
reply, reported cost and quota, answer time and turn-end time. Answer and turn-end times are absent for an unfinished
turn; on completion the answer time is the final answer's timestamp, falling back to the completion timestamp.

## Zone moves after a publish

- A zone whose move onto base failed stays listed for retry and is moved again at each
  queue-run pass that gets past its restart and position checks, until it moves. The orchestrator hears of a failure
  when the record does not already hold that same failure for the zone, so a repeat on the next pass is silent.

## Loop patrol and landing records

For a work-order record, `own_since` counts the tree's own commits from the
record's bookmark, or `zone/<zone>` when the bookmark is absent. The patrol
follows named work-order waits; it no longer derives stalled waits from v5.4
`--with` review sets or skips a work order because a land operation is live.
The patrol no longer reports reviews waiting or refused landings, nor sends the
old reviewer-wait requests. TEAM IDLE WITH WORK counts open work orders, not
held queue entries. Landing-enabled teams use the landing path for held-squash
patrol, idle lane cleaning and zone-branch backups. Patrol's riding-along REQUEST starts with the shared `ROUTING` text followed by its finding lines; the wake REQUEST retains `TEXT`.

`down --close` stops the team and, after the stop and wait, lists its terminals including finished ones. It removes each finished terminal, including the loop's, and reports removal errors. It names each live terminal not already named as left running or still running after the wait; a terminal without a recorded seat is named by its terminal name. It does not close the Herdr workspace. If the terminals port is unavailable, the close step does nothing. When ensuring the loop, the scheduler includes finished loop terminals in its listing, removes them without a kill, and kills and removes any live matching terminal before starting the replacement. The loop terminal carries `herdr.space` as the team product and `herdr.tab` as `<team>.Team`, using `dan.manifest.tab_label(team, tab)`; existing loop terminals still match by their seat labels.

At `up` and a successful seat start, the scheduler names the team's Herdr space and tabs in use through the app port. The space id and name are the team product; tab ids are `<team>.<tab>` and display names are the bare tab keys. `up` includes Team unless `--no-loop` and the tabs of observed seats. On each tick the loop names the space and tabs in use that this runtime has not named, including Team; it forgets tabs that go out of use so they can be named when they return. Each runtime checks app availability once; an unavailable app is logged and not queried again in that runtime. A new runtime names its view again.

On any `HerdrAppError` naming a space or tab, including an unknown id, no window or a hung window, the loop retries on ticks until `HERDR_NAME_DEADLINE_S` (60 seconds) from that space's or tab's first failure. When its deadline passes it logs once with the last error and gives up, without a line for each failed pass. A failed space stops that pass before its tabs and, after its deadline, stops tick naming until a later explicit naming pass; a failed tab does not stop other tabs. An explicit naming pass at `up` or seat start can try again. Naming never blocks a start.

## Interface: what other zones may rely on

What each call guarantees, what it refuses, and what other zones may rely on.

### Build queue `SlotAlways` contract

`dan.buildq.slot.slot_always.SlotAlways` supplies the `codeteam-slot --always`
contract used by landing: `VERB` is `--always`, `DEADLINE_FLAG` is `--deadline`,
`REFUSED` is 2, `QUEUE_FAULT` is 7, `DEADLINE` is 4, and `PREFIX` is
`ccdan slot:`. It also names the slot tool and its class: `TOOL` is `codeteam-slot`,
`CLASS_ENV` is `CODETEAM_SLOT_CLASS` (the environment variable that overrides a job's
class), and `FULL` is `full` (the class a landing validation run takes). The invocation
and exit behavior are described under `bin/codeteam-slot` below.

The `repr` of `dan.buildq.dependencies.SlotPorts` and its `Ports` subclass omits
`env`, including its keys and values. Equality still compares `env`.
The shared `CommandPorts`, `CheckPorts` and `RuntimePorts` omit `env`, and
`DeckPorts` and `PluginPorts` omit `environ`, from their representations as well;
comparison and hashing behavior is unchanged.

### Shared ports and adapters

- `SchedulerPorts` requires a `herdr_app` implementing `HerdrApp`. `open_runtime` accepts an optional `herdr_app` and passes it to the scheduler; when none is supplied it constructs `HerdrAppCommand(proc)`. `FakeHerdrApp.calls` records `available`, `name_space` and `name_tab` calls in order as tuples of the method name and supplied arguments; naming attempts are recorded even when they raise `HerdrAppError`. The fake learns valid ids through `know_space` and `know_tab` and raises `HerdrAppUnknown`, a `HerdrAppError`, for unknown ids. The command adapter raises `HerdrAppUnknown` when the app's error exactly matches its expected `no space` or `no tab` text with the requested id encoded using `json.dumps`; other failures remain `HerdrAppError`. Since that encoding escapes non-ASCII characters, an app error containing a literal non-ASCII id does not match.
- The Herdr app contract suite uses generated IDs by default. For the real-app observation only, `HERDR_APP_REAL_IDS=<space>,<tab>` supplies existing scratch IDs; without it the real leg is skipped. App-error, window-error and hung rows run only on the fake or scripted command legs. `available()` tests installation, not window responsiveness; a failed rename is not confirmed and may still take effect later. Contract failures are checked by type, not message text.
- When a process launch fails, `GitAdapter` with `history=True` maps a `FileNotFoundError` or `NotADirectoryError` cause to `GitError("no folder at <repo>")` if the repo is not a directory. With a `FileNotFoundError` and an existing directory it instead reports `<executable> not found`; other failures retain normal handling. `Wuji` maps a missing cwd, or a `NotADirectoryError` cause when cwd is not a directory, to `JjError("no folder at <cwd>")`.
- `HistoryGit.commit_requests(repo, revisions)` replaces `request_trailers`. It accepts separate Git revision arguments and returns commits oldest first as `(sha, values)` pairs, where `values` is the list of unfolded `Wuji-Request` trailers; a commit without one has an empty list.
- `RuntimePorts` has no herdr workspace field. `read_folder_record(files, folder)` uses `record_path` and `folder_record` to return the record path and parsed `WujiFolderRecord`, or None if missing, including when it vanishes before reading; other read or parse faults raise `WujiRecordFault` naming the record path.
- `RuntimePorts.git` is a late-bound `HistoryGit` field, omitted from representation and equality; it is unavailable until wired. `LandingPorts.promotion` is a late-bound `PromotionPolicy` field, not an initializer argument. `LocalLanding` binds promotion to `Ccwko`, using `~/.local/bin/ccwko` when it exists and otherwise `ccwko` on PATH.
- `LandingPorts.uid` accepts an integer or `None`. `dan.paths.landing.QUEUE_RUN_LOG` is `queue-run.log`; build queue settlement uses it for the landing runner log and as its default runner log name.
- `LocalFiles` selects its lock primitive at construction: `fcntl.flock` when `fcntl` imports, otherwise `msvcrt.locking`. POSIX release closes the descriptor without an explicit unlock; Windows locks one byte at offset `0x7FFFFFFE` and unlocks it before closing. `write_locked` truncates, seeks to the start and writes the holder record without requiring `os.pwrite`.
- `Launchctl.domain` is a read-only property, computed on access from the supplied UID or the current UID. Constructing `Launchctl` does not itself require `os.getuid`. `rusage_cpu` returns `None` off Darwin without loading the native process library.
- Patrol's guidance marks `HELD ON PURPOSE` as informational; for `REBASED` and `OLD LEAD` it directs the orchestrator to ask the lane, and for `LANDING REFUSED` it directs restoration of recorded ref positions or `accept-positions`.

### Shared path and model helpers

- `dan.model.patrol` builds the patrol note's text from two parts: `LEAD_IN`, the opening `PATROL (codeteam, riding
  along): `, and `ROUTING`, the text that tells the reader how to act on the lines. `TEXT` is `LEAD_IN + ROUTING`.
  A reader that needs only the opening or routing text uses that part and never slices `TEXT`. `ROUTING` ends with
  `Findings that wake the orchestrator: ` followed by every kind in `WAKES`, in order and separated by commas, then
  `. Lines: `. The list is built from `WAKES`, never from a second list, so it also appears in `TEXT` (decision
  patrol-preamble-wakes, Orc #17891).

- `dan.landing.shared.commands.tool_path(ports, path, sep=os.pathsep)` gives the landing tool's own folders, then
  `path`, each entry once. It splits and joins on the platform separator `sep`; only when `sep` is `:` does it add
  the POSIX fallback folders (Homebrew's bin with the tool's folders, `/usr/bin` and `/bin` behind `path`).

- `dan.paths.nested_test_file.is_nested_test(path, skip_dirs=frozenset())`
  accepts a slash-separated path only when it has a folder, its filename matches
  `test_*.py` or `*_test.py` case-sensitively, and no folder begins with `.`
  or belongs to `skip_dirs`.
- `dan.paths.held_ticket.held_ticket(env, q, files, proc, pid, read_table)`
  returns the named running job only when its ticket is a bare name, its holder
  is the caller or an ancestor, and the holder is alive with the recorded start
  bound; otherwise it returns `None`. It reads `CODETEAM_SLOT_TICKET` before
  `CODETEAM_BUILDQ_TICKET`; `CODETEAM_SLOT_HELD` alone grants no turn.
  `dan.paths.pid_started.pid_started` uses a slot's submitted time, or a
  run's started time plus `RUN_STAMP_SLACK` (one second), including a
  fallback run; a missing or nonnumeric stamp gives `None`.
  `dan.paths.runs_under.runs_under` follows the supplied process table and
  refuses an invalid ancestor before reading it. `dan.paths.ticket_env.TicketEnv`
  names these environment variables. Zone test child environments retain
  `CODETEAM_SLOT_TICKET` as well as `CODETEAM_BUILDQ_TICKET`.
- `dan.model.is_director.is_director(row) -> bool` returns true exactly when the dictionary's `agent` is `director`; a `role` alone does not select a Director seat.
- `dan.model.plugin_install_path.plugin_install_path(record_text, plugin)`
  reads the installed-plugins record and returns the first non-empty string
  `installPath` in an entry under a key whose part before `@` equals the
  plugin name. It skips non-list values and non-object entries; malformed or
  missing records and no matching path return `None`.

### Lane edit rules in `dan.paths.walls`

The one rule for "what may this lane edit", with one exception, SPEC v5.5 §18 item 2: a generated file the lane's v5.5
request may carry (see the `refused_by` bullet). `share/claude-hooks/zone-guard.py` uses it for every edit by a zoned or walled
lane (an unwalled `.` lane is checked only for orchestrator-owned paths, see the guard paragraph below).
`codeteam push-up` uses it too (`walls_refusals` in `bin/land_v55/session/doors/walls_refusals.py`, ruling R-3), listing each refused path with its
owner; push-up takes no generated-file exception, so it lists such a file as refused.
With `<CODETEAM_HOME>/lib` on `sys.path`, import `Walls`, `refused_by` and `generated_crossing` from
`dan.paths.walls`. The program binding `dan.program.walls.load_walls` supplies local file readers to
`dan.hooks.zone_guard.ownership.load_walls`. Importing the rules reads no environment or files.
For a ccjin team, the zone guard also refuses an Edit, Write, MultiEdit or NotebookEdit under `validation/jin/` (matched case-folded): only ccjin writes receipts there. An integer `[land] jin` selects ccjin only when it is `2`; without an integer, a list or tuple `[land] root_files` containing `jin.toml` selects it. A Bash run of ccjin is not refused.

The zone guard adds one more exception, which push-up does not take: the team's `team/guard-allow.toml`, read anew on every call (Bob #13922).
Its tables are `["*"]` (every lane) and `[<lane>]`, each with `write = [...]` and `run = [...]`: absolute or `~` paths
outside the repository, where a listed folder covers what is under it. An entry inside any worktree of the repository is
ignored (walls come only from the manifest's `owns`, Orc #14213).

- `Walls(lane, zone, owns, lanes, zone_docs, orchestrator_owns=())`: a frozen dataclass of one lane's facts. `lanes` is team.json's
  `"lanes"` as is (an entry may lack `owns` or `path`; one that is not a dict is skipped); `zone_docs` is
  `zone/zone-docs.json` (keys starting `_` are comments); `orchestrator_owns` (a tuple, the last field, default `()`, so an existing
  `Walls(...)` construction keeps working) is the manifest's list of paths the orchestrator owns (settled S-8); the manifest's top-level `charter` key (read by `lib/dan/hooks/zone_guard/charter.py`, not a `Walls` field) is a file path whose text `mode_start.py` shows again to the orchestrator and the designer on a compact start, and unset, empty, unreadable or missing prints nothing; the top-level key `workshop_files` (also not a `Walls` field) is read by `lib/dan/hooks/zone_guard/workshop_refusal.py`: every session is refused a write to a path under one of its entries, whatever `orchestrator_owns` or `lane_shared` say, except the designer's session and its subagents (`CODETEAM_SESSION` names an `[[assistants]]` entry with role `designer` and there is no `CODETEAM_SWT`); with the key unset, nothing is refused. Methods: `others()` is `[(lane, path or glob)]` that
  other lanes own (their zone folder, unless it is `""` or `"."`, and their `owns`); `walled()` is true for a
  whole-repo lane (zone `"."`) when `others()` is not empty; `orchestrator_owned(rel)` is true when `rel` matches an entry of
  `orchestrator_owns` the way `owns` matches (the folder and what is under it, an exact file, or a glob), or matches one with
  case folded on both sides; `in_area(rel)`; `in_g1_zone(rel)` is true when `rel` is in the lane's zone as land's G1 builds it (`Team._zones`) and matches it (`touches_zone`): a `.` lane with `owns` has exactly its `owns`, a `.` lane without `owns` the whole repo, any other lane its zone folder and its `owns`; it does not apply `orchestrator_owns` or `refused_by`, callers ask those; `owns_doc(rel)`; `lockfile(rel)` is true when `rel`'s file name is in `LOCKFILES`
  and `orchestrator_owned(rel)` is false: a lock file every lane may edit, anywhere. `refused_by` and the landing tool's
  wall check (`check_work_order`, `bin/land_v55/core/queue/check_work_order.py`) both ask it (R-3, D540). That wall check
  also lets through a generated file outside the zone whose input the same change edits, unless `orchestrator_owns` names it,
  and a ccjin receipt under `validation/jin/<check>/` that ccjin accepts for a declared check (its signature holds and its
  file name is its id), the tests list such a receipt names, or a receipt the request removes while the tree holds an
  accepted one for that check; any other file under `validation/jin/` or `.jin/` stays outside the walls
  (`g1_outside_walls`, `jin_receipts_passing`, SPEC v5.5 §18 step 3). For a member of a `codeteam-land <m> land WO --with WO2 ...` set, its own
  files leave out each commit on another member's own first-parent chain that is not on its own (`work_order_files`,
  `bin/land_v55/core/queue/work_order_files.py`), since that member's check walls them; a merge commit of its own that carries edits of its own (an edit made while
  merging a partner) stays its own, with those files (`own_commits`, `bin/land_v55/core/review/own_commits.py`). A
  merge carries own edits when some file in it differs from that file in each parent and, for a two-parent merge, its
  tree differs from the clean `git merge-tree` result of its parents or the parents conflict; a tree that is the
  parents' clean auto-merge carries none. An octopus merge has no such test: any file that differs from every
  parent counts. A member that fast-forwards onto
  a partner's tip has the partner's commits on its own first-parent chain, so they stay its own and it is refused for
  the partner's files outside its zone, as a lone work order would be: merge partners with `--no-ff`.
- `load_walls(*, lane, zone, owns, team_json, codeteam_home, manifest=None) -> Walls`: strips whitespace and `/` from `zone` and
  each `owns` entry (empties dropped), reads `team_json` (a path, or `None`) for the lanes and
  `<codeteam_home>/zone/zone-docs.json`. A team.json that is missing, unreadable, not JSON or without a `"lanes"`
  object gives `{lane: {"path": zone}}` (no other lane's area); a missing, unreadable or non-object zone-docs.json gives `{}`. Call it
  explicitly; nothing runs at import. `manifest` (a path, or `None`) is the team's manifest TOML (`teams/<team>.toml`,
  the path in `CODETEAM_MANIFEST`); it is read with `tomllib`, only inside `load_walls`, for the top-level list
  `orchestrator_owns` (settled S-8), whose entries get the same strip as `owns` (whitespace and `/`, empties
  dropped). `None`, a missing or unreadable file (a folder too), bad TOML, an absent key, or a value that is not a
  list gives `()`: a team whose manifest does not set the key changes nothing. A top-level key must come before the
  first `[[lanes]]` table, or TOML puts it inside that table and it is not seen.
- `refused_by(rel, walls) -> str | None`: `rel` is repo-relative, as git records it. First rule, ahead of every other
  (lockfiles, the lane's own area and `owns`, its own SPEC and INTERFACE, S-7): when `walls.orchestrator_owned(rel)` is
  true it returns `ORCHESTRATOR`, for every lane (zoned, walled or an unwalled `.` lane).
  Otherwise `None` means the lane may edit it: a lockfile anywhere (`Cargo.lock`, `Package.resolved`), a path in `walls.in_area`, or the lane's own SPEC and
  INTERFACE (`walls.owns_doc`). One exception to `in_area` (settled S-7): for a walled lane, `refused_by` does not
  take `in_area`'s word for a file in `docs/reference`, `docs/_public/reference` or `docs/internal/reference` named for another lane, or listed in
  `zone_docs` for another zone; it returns that doc's owner, as below (`in_area` itself still says True). Zoned lanes
  and an unwalled `.` lane are unchanged. Otherwise it returns the owner, so push-up can
  list each refused path with its owner: for a file in one of those three folders whose name `zone_docs` lists, the lane whose
  zone `zone_docs` names (`ORCHESTRATOR` when no lane has that zone); for one carrying a lane's zone name, that
  lane; else the first lane in team.json order whose area (zone folder and `owns`) matches,
  else the same match with case folded, else `ORCHESTRATOR` (no lane owns it). A walled lane is never its own
  owner. The guard needs only `None` against not `None`.
  One exception, in the guard and not in `refused_by` (SPEC v5.5 §18 item 2,
  `lib/dan/hooks/zone_guard/generated_write.py`): a write (the Write and Edit tools, or a shell write) the walls
  refuse still goes through when the path is in one of the lane's v5.5 request folders (`<team>/wo/<lane>/<name>`;
  a Wuji request folder of this lane (`wuji_kind`,
  `lib/dan/hooks/zone_guard/wuji_kind.py`; shared's `dan.paths.read_folder_record` finds its
  `wuji-folder.json` in the git dir the folder's `.git` file names, and reads it; a plain repository's `.git` directory is not a record source;
  a `.git` pointer whose first line is exactly `gitdir: ` names no record; the reader uses the first line, treats ENOENT and ENOTDIR as missing, and raises `WujiRecordFault` naming the path when the `.git` entry or record cannot otherwise be checked)), the
  manifest's `[land] generated` table is not
  empty, `generated_crossing` (`lib/dan/paths/walls.py`) lets the path cross given the request's changed paths
  plus the path. The changed paths: git's working tree against the
  base, the newer of the merge-base with `refs/heads/zone/<lane>` and, when the Wuji record has a `base` key, the
  merge-base with it, which must be a lowercase 40-hex commit id, else it refuses; with no `base` key, the zone merge-base
  alone; plus untracked files. An unreadable record or one the shared reader refuses (bad JSON, a non-object,
  unknown kind, missing or non-string zone, invalid path lists or base, or JSON nested too deeply) refuses,
  naming the file and reader's reason. A git failure, a merge commit between the base and HEAD, or two merge-bases not in line
  refuses. A zone ref moved back never takes the base below the merge-base with the record's `base`; a
  record with no `base` key reads the zone merge-base alone; a `base` that is not a lowercase 40-hex commit id, or names no
  commit, refuses. The guard reads only `wuji-folder.json`; a folder holding only `mortar-folder.json` is refused.
  Wuji's join and resolve rewrite that `base` when they replay a request whose record names
  partners; its join of a request with no partners, and a plain rebase, leave it as it was, so after either a zone ref
  moved back makes the zone commits above the old `base` count as the request's own.
  `git add`, `git rm` and `git mv` of such a path stay refused; shell commands that write, move or delete it are judged like
  the Write and Edit tools. Because a regenerator may replace a file by `mv` or remove it first (Orc #10273), shell `rm`, `unlink`
  and `mv` count as writes under §18 item 2: the guard lets them through only for generated globs whose inputs the request
  changes, and G1 (§18 item 3) checks the same rule at landing.
- Constants: `ORCHESTRATOR` (`"orchestrator"`), `LOCKFILES`, `OWNED_DOC_DIRS`
  (`("docs/reference", "docs/_public/reference", "docs/internal/reference")`): the folders where a zone's SPEC and
  INTERFACE and their copies live, named for the zone.

The guard (`share/claude-hooks/zone_guard/lane_rule.py`) builds its `Walls` through `load_walls` and passes `manifest=manifest()`, which is
`CODETEAM_MANIFEST` when set (zone-tool reads a leading `~` as HOME; both launchers export it), else `<codeteam home>/teams/<team>.toml`. Its `holds_zone`
(staging a folder that holds the zone or its docs is fine) treats `docs`, each `OWNED_DOC_DIRS` folder and their
parents (`docs/_public`, `docs/internal`) alike. For the hook's team location, `CODETEAM_HOME` defaults to
`$HOME/devlop/team-dan/design/dan`. The guard treats that resolved production checkout and its descendants as inside
this repository, using case-folded path comparison.

The status-line metrics capture hook uses a non-empty `CLAUDE_METRICS_DIR`, expanding a leading home or resolvable
named-user home, or defaults to `$HOME/.local/state/ccdan/statusline` when the variable is unset or empty. An unknown
`~user` remains literal, so the hook writes under that relative path in its working directory.

The lane's own copies, as the guard knows them, are its standing worktree folder (`workcrews/<lane>/`),
`wo/<lane>/<name>` request trees, `zwt/<lane>` (the v5.5 zone folder) and `.claude/worktrees/` trees under the team
folder; another lane's `zwt/` or `wo/` folder, a look-alike (`zwt/<lane>X`) and a file directly in `zwt/` are outside.
A lane session's `ccwuji` command is judged by `check_ccwuji`.
Every codeteam session's guard refuses ccwuji's `land`, `publish` and `publish-hotfix` (`check_ccwuji_landing.py`), with a line naming `codeteam-land`, unless the session is the integrator's own (`integrator_session.py`: the manifest assistant whose agent is `integration-builder`) or the command holds a help flag (`--help`, `-h`, `--version`); the integrator's subagents are refused (SPEC v5.5 §11).
The agent verbs are `status`, `save`, `resolve` and `absorb`, in the lane's own folders only (`resolve` and `absorb` in a
request folder). `--actor` is refused on a verb that writes (`save`, `absorb`, `resolve`); a read (`status`, `log`,
`stats`, `help`, and a help flag `--help`, `-h`, `--version`) takes any flag, `--actor` included; `log`, `stats`, `help`
and the help flags pass anywhere. Every other verb is refused to agents, an unknown one included, `join`, `need`, `undo`
and `snapshot` among them, and runs through the seat's commands (`codeteam-land`) and the hooks (SPEC v5.5 §11 "What an
agent runs"). Refusals print with the CCWUJI: route. Not judged: ccwuji inside another command's arguments, and git's
hooks running `ccwuji guard-hook`.

Stop and SubagentStop: for a lane session (or subagent) whose working folder lies in one of the lane's Wuji request or
attempt folders (`.git` names a git dir whose `wuji-folder.json` has that kind and the lane as zone), each hook first starts
`<ccwuji> snapshot --actor codeteam-zone-guard` in that folder. It runs detached and is never waited for. `<ccwuji>` is
`CODETEAM_CCWUJI`, else `ccwuji` on PATH. A non-zero exit is logged to `~/.claude/audit/hook-events.log` as
`result=ccwuji_snapshot_failed`. Zone folders are skipped, since Wuji refuses a snapshot there. The session's Stop hook
(zone-guard.py stop) runs it from the session's cwd. The SubagentStop hook (zone-guard.py subagent-stop) runs it for a
subagent, from the cwd of the last record in agent_transcript_path, since the hook input's cwd is the parent session's.
Both are detached and print nothing.

For an unwalled whole-repo lane (zone `"."`, no other lane's area in team.json) the pretool hook runs in full when the
manifest's top-level `orchestrator_owns` is non-empty, and for that lane it refuses two kinds of change to a path
`walls.orchestrator_owned` matches, inside the lane's own worktrees under `~/devlop` or `~/dev_docs` (the folders the guard guards for every lane).
The first is a write: Edit, Write, MultiEdit, NotebookEdit, and the shell writes the guard parses (redirects, `tee`, `sed`
or `perl -i`, `cp`, `mv`, `rsync`, `install`, `ln`, `link`, `ditto`, `rm`, `rmdir`, `touch`, `truncate`, `unlink`, `patch`, which judges each file its diffs write or delete: the `---`, `+++`, `***` and `Index:` names, taken as written, cut by `-p` and put under `-d`, `git apply`, which judges the same for its `---`, `+++`, `diff --git`, rename and `copy to` names, quoted ones unquoted, cut by `-p` (rename and copy names by one fewer, none under `-p0`) and put under `--directory`, from the folder `-C` gives; for `sudo -e`, `sudo --edit` and `sudoedit`, each file they name). `patch` refuses a diff whose `---`, `+++`, `***` or `Index:` name holds a raw NUL byte, and `git apply` one whose `---`, `+++`, `diff --git`, rename or `copy to` name holds one, raw or as `\000` in a quoted name (a `copy from` name, which git only reads, is not judged), naming the diff file. The words of `awk`, `gawk`, `mawk` and `nawk` are read as awk, not as a shell line: the `>`, `>>`, `|` and `|&` target of a `print` or `printf`, each `system()` call and each `| getline` command is judged as the write or shell line it is, and is refused unless it is one string literal; the code-loading options `-i`, `-l`, `--include`, `--load` and their `-W` forms, and `@load` and `@include`, are refused. A `getline < file` is not judged, and neither is a program file (`-f`, `--file`, `-E`, `--exec`). A shell write target is read as zsh (the Bash tool's shell) would: each word its braces expand to, HOME and CODETEAM_* expanded, a glob read as the files it matches (a recursive `**` reads at most 10000 folders and gives at most 1000 matches, symlinked and hidden folders not followed). In a lane session a target the guard cannot fully expand is refused: an unresolved `$`, a backtick, braces past the limit, a glob with no match, a `**` past either cap, a glob that could name the allow list or a folder above it, or a relative path whose folder is unknown (after a `cd` it cannot follow, a `cd` of several dirs, or under `sudo -i` or `sudo -R`) (Orc #15471, #15525). So is a `$` target that ends in guard-allow.toml. `ln` without `-s`, `cp -l` and `link` also judge their sources. A word whose braces expand is also judged read with its braces kept (the guard cannot tell a quoted `'{a,b}'` from an unquoted one), as a destination of `cp`, `mv`, `rsync`, `install`, `ln`, `ditto` and `link`, and as a source where the command writes its sources (`mv`, `ln` without `-s`, `cp -l`, `link`); a glob in that reading that matches nothing is not refused. A one-path `ln SRC` is judged as the write of `./basename(SRC)` in the folder it runs from. A copy into a folder above the allow list is judged by each landing name; `ditto` is judged at the folder. Tool paths and diff names are judged as written. `git apply`'s relative file names in an unknown folder are refused, as is a `git apply` with a `-C` holding `$`. The
second is `git add`, `git rm` and `git mv` (for `git mv`, the source and the destination are both judged). The housekeeping exceptions of any lane (classify's "own" rules, listed under
"Not in it" below) apply to both. For the git commands, the guard skips the pathspecs it skips for every lane: `.`, `:/`,
`-A`, `:`-magic pathspecs, `$`-paths, a relative path after a `cd $VAR` or under `sudo -i` or `sudo -R` (the folder is unknown unless git's `-C` names one without `$`), and folders that hold the zone or its docs (the repo root, `docs`, the reference
folders and their parents). `git restore`, `git checkout`, `git commit`, `git push` and other subcommands are not checked
for that lane, and the R-1 scratch-clone refusal does not apply to it. Push-up's walls check still refuses a push that
changes such a path. Nothing else is refused for that lane but `du` and `df`, the package-manager cases, ccwuji's landing verbs, the ccjin receipt refusal (an Edit, Write, MultiEdit or NotebookEdit under `validation/jin/` of a ccjin team, as selected above), the workshop-file refusal (a write, `git add`, `git rm` or `git mv` of a path under the manifest's `workshop_files`) and the unreadable-input refusal below: no zone fence, no test-route, make or build refusal. The
write and git refusal names the orchestrator (the manifest's `[seats].orchestrator` when non-empty, else `Orchestrator`) and the manifest's `orchestrator_owns`. Without the key, or with it empty, the pretool hook judges for such a lane only a Bash command's package managers, `du` and `df`, ccwuji's landing verbs, and a command whose check raises a ValueError or RecursionError (below), and the ccjin receipt refusal and the workshop-file refusal on the four edit tools; other tools pass.
The package-manager cases (`check_package_manager.py`): a global install (`-g` or `--global` with any value but false, short flags run together carrying `g`, `--location global`, yarn's `global`, `npm_config_global`, `npm_config_location=global`); a project root that cannot be known, is not found or is outside the walls (the start folder can come from `--dir`, `-C`, `--prefix` or `--cwd`; an `npm_config_prefix` in the command's environment does not move it, but the root found from it is judged as well, so it can only add a refusal); a workspace file (`pnpm-workspace.yaml`, or `package.json` with `workspaces`, or one that cannot be read, is too deeply nested to parse, or is not a JSON object) in a folder above the root that is outside the walls (`outside_workspace_file.py`); a `--workspace`, `-w`, `--filter` or `-F` target naming a folder outside the walls, or one unknown (`$`/backtick); `corepack enable` without an `--install-directory` inside the walls. Zoned and walled lanes are refused the same cases. A manager behind a wrapper the guard does not read, such as `xargs` or `su -c`, is not seen.
In both the full check and the package-managers-only one, a ValueError or RecursionError that escapes a check (a path or command word holding a NUL byte, say, or a command nested too deep) refuses the call: the guard cannot read the input (`unreadable_input.py`). A command line the tokenizer cannot read (an unclosed quote, or a `$'...'` holding an escaped quote) is refused outside the package-managers-only check (with a hint to drop the comment when it holds a `#` that may start one), after its substitutions are judged; in the package-managers-only check its substitutions are judged and the rest of the line passes. Pretool's stdin JSON nested too deep to parse refuses the call (`the guard cannot read the input`); other hook events let it run. A line whose command substitutions (counting eval, `bash -c`, `env -C`/`-S` and `sudo -s` inner commands, each under every folder its line runs in) would be judged more than 1024 times is refused (`the guard cannot judge this many command substitutions`; `judge_substitutions.py`). The harness guard refuses the same two inputs (`harness_guard/main.py`, `inner_target.py`), with a limit of 256 judgements.
The orchestrator's own session (`CODETEAM_SESSION` `orc`, no `CODETEAM_SWT`, `CODETEAM_MANIFEST` set) is checked
differently: its writes, `git rm` and `git mv`, and the git forms that rewrite the worktree are refused only in or on a
code package folder, naming the lane whose area covers it or saying it has none (D587, `orc_package_refusal.py`);
the package-manager cases above and ccwuji's landing verbs are refused too, "inside the walls" meaning a folder under `~/devlop` or `~/dev_docs` that is in a git
worktree; `orchestrator_owns` is not read for it, and `git add` is not judged, except that a path under `workshop_files` is refused to it by `git add` (and `git rm` and `git mv`) as by a write. In pretool, a designer's or Kong's session gets the package-manager cases, `du` and `df`, ccwuji's landing verbs, the ccjin receipt refusal and, on the four edit tools, the workshop-file refusal (the designer's session is not refused it) alone.

After each Bash call of a lane and of its subagents in the lane's Wuji request folder (a zone or attempt folder is not checked),
the zone-guard context check
(`share/claude-hooks/zone_guard/shell_writes_check.py`; SPEC v5.5 §18.2 and §18.3) judges the paths the call changed there
as land's G1 does. A changed path is kept when it is in the lane's zone (a `.` lane with
`owns` has its `owns`; a `.` lane without, the whole repo; any other lane its zone folder and `owns`) or is a lock file,
a `lane_shared` path or the lane's own reference doc, and `refused_by` lets the lane edit it; or when it is a generated
file that crosses (`generated_write`) and `orchestrator_owns` does not name it. A ccjin receipt or tests list that G1's
receipt rule lets cross is kept too. Every other changed path, one in no lane's zone included, is undone and the block
names it. A new untracked file is copied to `<LANE_DIR>/ledger/shell-writes/quarantine/<tool_use_id>/` and removed. A
tracked path has its patch saved there and is restored to the request's base in the worktree and the index (removed
where the base has no such path). A path the call also committed stays in HEAD; the block says so, since G1 refuses it
at landing. Left as they are and named: a path changed before the call, a folder (a nested repository included), a
special file (a FIFO, socket or device, never opened or copied), and a path git cannot restore. The guard is stricter
than G1 in three cases, each a boundary against land: a path `orchestrator_owns` names inside the zone; a zone's
reference doc outside the reference folders; and, for a walled whole-repo lane, a path in another lane's area or a
reference doc named for another lane, which G1 keeps because it reads that lane's zone as the whole repo. The check sees
no write a process makes after the call returns, no other call's write in the same worktree during this one (counted as
this call's), nothing after a call that leaves git unable to read the request's changes (a merge, say), and nothing
after a call during which the request base moved, or HEAD moved to a commit that does not hold the HEAD recorded before the
call (a reset or rebase, say): that call is logged as skipped, nothing is undone and it is not blocked. If the post-call
Wuji record cannot be read or is invalid, the check blocks and names the fault without judging or undoing the changes.
If the record is missing or no longer identifies a request folder of the lane, the check logs a skip instead. A call that only
moves HEAD forward onto commits holding the recorded HEAD is still judged. G1 still
judges every path the request lands.

Case: paths match exactly (`V2/x` is not inside `v2`, and a glob is matched with `fnmatchcase`). Case is folded
only to refuse more: a walled lane's `in_area` refuses a case-only match of another lane's area, and `refused_by`
names an owner for a case-only match. A zoned lane (zone not `"."`) never has `V2/x` in its area, and `refused_by`
may name the lane itself for such a path. A whole-repo lane with no other lane's area owns every path.

Not in it, and still the guard's alone (classify's "own" rules): the lane's scratchpad and ledger, `/.claude/`
and `.claude/`, `.ledger.md`, `cargo-target*`, `.test-record-<hex>.json`, a path outside any worktree, and an untracked
file at a worktree's top (one that matches no tracked top entry even with case ignored). They are worktree
housekeeping, not what a push may change. `codeteam preflight-lookup`'s plan record
`<tree>/.test-record-preflight-plan.jsonl` (one JSON line per call: time and files; the plan is the union of its
lines) is not matched by the `.test-record-<hex>.json` rule: `.gitignore`'s `.test-record*` ignores it, but classify
names it exactly and returns "own" (`lib/dan/hooks/zone_guard/classify.py:56`), before the untracked-file-at-the-top check. Nor does
classify say what a push may change: it answers only who owns a path.

### Reinstalling a launchd job

Programs construct `dan.adapters.launchd.Launchctl` with process, files and clock ports and the user's UID.
Land and Herdr use `dan.program.services.launchctl` to bind the text-mode command runner and inherit stdin.
The default poll interval is 0.2 seconds and the retry delay is 2 seconds. Logic takes a `dan.ports.launchd.Launchd`.

- `reinstall(label, plist)` retires the previous label for jobs under `com.codeteam.`. If the previous job
  stays loaded, the current job is untouched and the result is
  `ReinstallResult(False, "<old label> is still loaded after its bootout")`. Other prefixes skip retirement.
  The installer requests bootout of the current job, waits for it to unload even if bootout fails, then
  runs bootstrap. The frozen result has `installed=True` and `reason=None` on success.
- The adapter's `wait_for_bootout(target)` calls `launchctl print` until the first nonzero exit, sleeping
  only between attempts. Reinstallation has no poll limit. The adapter's `bootstrap(domain, plist)` retries
  once after a failed command. A second failure returns the stripped stderr, including an empty string.
  Installation reports `ReinstallResult(False, "launchctl bootstrap failed: <stderr>")`.
- `retire_old_label(label, agents)` boots out `gui/<uid>/<old>` and removes both the file named
  `<old>.plist` and every plist with that Label. The current job and its plist are preserved. A successful
  bootout waits for unloading. A failed bootout checks whether launchd still has the job. Retirement
  returns true only once the old job is gone.
- `old_job_installed(label, agents)` checks the filename and plist labels without querying launchd.
  `old_job_present(label, agents)` also checks the loaded job if no plist was found.
- `installed_jobs(prefix, agents, program=None)` returns label and path pairs in filename order for labels
  starting with the prefix and a dot. When given, the program must be in ProgramArguments. Unreadable
  and invalid plists are skipped. The queue runner and watchdog retire each old label for this checkout’s
  program, including suffixed jobs. A job still loaded refuses installation with exit 1.
- `dan.model.jobs` defines `PREFIX` (`com.codeteam`), `OLD_PREFIX` (`com.bob`) and the runner `LABELS`.
  Its `old_label(label)` maps `com.codeteam.codeteam-land.x` to `com.bob.codeteam-land.x`. A missing
  current prefix or dot raises `InvalidLabel`, a `ValueError` and `LaunchdError`, before retirement.
  `dan.buildq.settlement.runner_jobs(repo, agents, files=...)` reads both prefixes, preferring the current
  copy when both name the same job.

### Build queue runner labels in `dan.buildq.launch`

- `buildq_labels(root, qdir, agents, *, files, expand) -> list[str]` returns the `Label` of every launchd plist in `agents`, in name order, that runs
  `root`'s `bin/codeteam-buildq` (a `ProgramArguments` entry) on the queue `qdir`. A plist's queue is its
  `EnvironmentVariables` `CODETEAM_QUEUE_DIR`, else `run/queue` beside `bin/` under `root`; a runner of the same program on
  another queue is left out. A plist that cannot be read is skipped, a truncated XML plist included, as is one that is
  not a plist file, is not a dict, or has no `Label`.

### Process liveness through `dan.ports.proc.Proc`

Programs supply `dan.adapters.proc.ProcAdapter`. Its `pid_alive(pid, *, started=None)` rejects invalid,
nonpositive, absent and zombie process IDs. Another user's process may be alive. A known process start later
than the job's whole start second means the PID was reused. If the kernel cannot report process state, the
fallback is per platform: on POSIX the kill-zero probe (`os.kill(pid, 0)`) supplies the answer; on Windows, which has
no signal 0, the adapter's platform process query answers. On Windows, `signal(pid, 0)` is a liveness check only and
goes through `pid_alive`; it sends nothing.

The port also answers process queries. Each one reads and never signals:
- `command(pid)`: the command line of a running process the caller may read, else None.
- `cwd(pid)`: the working directory of a running process the caller may read, else None.
- `children(pid)`: its direct children only, not their descendants (`descendants` gives those).
- `find(text)`: the readable processes whose command line contains `text`, never the caller itself.
- `pgid(pid)`: the process group, or None for an invalid pid or a POSIX pid rejected by liveness. Windows raises `ProcessError` for every positive pid.
- `parent(pid)`: the parent pid, or None when liveness rejects the pid; Windows also returns None when the recorded parent's later birth shows pid reuse. An unreadable process list raises `ProcessError`.
- `cwds()`: process ids mapped to working directories, with None for an unreadable directory while the pid remains alive. An unreadable or empty process list raises `ProcessError`. On Linux the adapter lists `/proc`; on other POSIX systems it uses `ps` and `lsof`. New `ps` and `lsof` queries have a 30-second deadline; `lsof` output is used even on a nonzero exit. Windows parent and directory enumeration use a strict snapshot that raises on failure or an empty list; the ordinary snapshot retains its empty-list failure result.

On Linux, process birth is read from procfs start ticks and boot time; a zombie is identified by its state, and an unreadable or absent record yields None.

The adapter chooses its POSIX or Windows implementation when it is built. That choice is how the program wires it,
not part of the port.

`ProcAdapter.run` uses a deadline supplied by its caller. On expiry it attempts to end the whole process tree and kills the direct child even if the tree kill fails; it drains the output pipes for at most two seconds, then raises `ProcessError` with the timeout and output collected. `GitRemotes.remote_refs`, `push_ref` and `fetch_branch` accept keyword-only `timeout`: `None` leaves the call unbounded, while an expired deadline raises `GitError` with `timeout` set, `code` None and empty stdout and stderr. The caller supplies the limit; these calls set no default deadline.

`spawn_detached(..., lock=token)` hands a lock the caller holds to the child it starts. The token is a Files lock
token, never a raw descriptor. On POSIX the adapter passes the lock's descriptor to the child, and the child holds the
lock until it exits; closing the caller's token afterwards does not release it, so the lock is never free between the
two. On Windows a child cannot keep a lock once the parent closes its handle, so `lock=` is refused with
`ProcessError` and no child is started; the caller starts it without a hand-over (Bob, 2026-12-28, `windows-lock-handover` option A: for isolated qualification only, with no competing build run in that worktree while it warms). The fake records the token and keeps the lock taken while its child lives, as the POSIX adapter does. How
the adapter reaches a token's descriptor (`ProcAdapter(files=...)`) is wiring, not part of the port.

`start_job(..., stdin_null=False)` inherits stdin by default; `stdin_null=True` or a log sends stdin from the null device. The fake records `stdin_null` on its invocation. `start_job(..., new_group=False)`: with `new_group=True` the child leads a process group of its own, so an interrupt
sent to that group reaches it and its children and nothing else. On POSIX the child gets its own group; on Windows it
is started with `CREATE_NEW_PROCESS_GROUP`, and an interrupt to it goes as `CTRL_BREAK_EVENT`, because Windows
delivers a console control event only to a group the child leads. On Windows the adapter sends that event only to a pid it started as a new-group job; another pid keeps the terminate behavior. The default leaves the child in the caller's group,
so a caller's own Ctrl+C behaves as before. The build queue's slot and xcodebuild watch pass `new_group=True` (ADR 2072), so a terminal Ctrl+C reaches their tool through signal forwarding if it is still running 2 seconds later. On POSIX, a tool reading the terminal from its own background group is stopped by SIGTTIN; the slot and the xcodebuild watch give their tool `/dev/null` as stdin.

### share/codeteam_source_mtimes.py: a cloned tree's unchanged files take their source's mtimes

Import by path as above: `from codeteam_source_mtimes import source_mtimes`. Pure stdlib.

- `source_mtimes(source_tree, dest_tree) -> None`: call it once after build output is cloned into a new tree. Each
  regular file under `dest_tree` whose counterpart at the same relative path in `source_tree` is a regular file with
  the same bytes takes the source file's mtime (nanoseconds; its own atime is kept), so cargo reads the cloned build
  output as fresh. Changed files, files missing from `source_tree`, and symlinks keep their mtimes. Folders named
  `.git`, `cargo-target`, `target`, `DerivedData`, `.build` or `node_modules` are not walked, at any depth
  below `dest_tree`. Commit times are never used. An OSError on one file skips that file; a `source_tree` that is
  not a folder changes nothing.

### Seat names in `lib/dan/manifest/seats.py` (SPEC v5.5 §24.3)

Runtime code, hooks and zone tests import `seat_name` from `dan.manifest.seats`.

- `seat_name(manifest: Mapping, seat: str, zone: str | None = None) -> str` returns the configured value
  from `manifest["seats"]`. An empty value or missing key uses the default below; `seat_is_set` answers no.
- The nine keys and their defaults are `orchestrator` (Orchestrator), `designer` (Designer), `reviewer` (Reviewer),
  `lander` (Lander), `publisher` (Publisher), `security_reviewer` (Security reviewer), `coordinator` (Coordinator),
  `docs` (Docs) and `docs_review` (docs-review).
- A coordinator with a zone gets the suffix `-<zone>`. Other seats ignore the zone.
- An unknown key raises `ValueError`. The lookup ignores `orc_name` and `guard`.
- Loop seat-name callers use `seat_name`, which treats blank names as missing.

### Crossing receipt paths in `dan.jin.crossing`

`passing(tree, files, *, status, exists, read_text, matches, head_blobs)` returns the subset of paths
allowed through the G1 walls. The caller supplies ccjin status, file lookups and the Git tree listing.
Only `validation/jin/<folder>/<name>` paths in a folder with one accepted receipt qualify. A receipt can
name the current or earlier tests list. A removed 16-hex receipt or tests list also needs a receipt blob
for that check in HEAD. See `zone/tests/test_codeteam_jin_receipts_passing.py`.

### Installer records in `dan.team.install`

- `install_record(path=None, *, files) -> dict` reads the record that `codeteam install` writes (SPEC v5.5 §25). With no `path` it reads
  `DEFAULT_PATH = "~/.codeteam/install.toml"`, and `~` is expanded each time it is called; `path` may be a `str` or a `Path`.
  The file is TOML with three tables: `[harness]` holds one boolean per harness (`claude_code = true|false`), `[branches]`
  holds the strings `develop`, `candidate` and `main`, and `[mirror]` holds the string `remote`, the default mirror remote.
- It returns `{"exists": bool, "harness": {name: bool}, "branches": {"develop": str, "candidate": str, "main": str},
  "mirror_remote": str}`. `exists` is False when there is no file, so a caller can print "codeteam install has not been run".
- `harness` always holds `claude_code`, False when missing; other boolean keys pass through. A missing or blank branch reads as
  its own name; a missing or blank mirror remote reads `origin`.
- A file that does not parse, a section that is not a table, or a value of the wrong type raises `ValueError` naming the file path.

### Team history through dan.wujiflow

The landing entry adds the checkout’s `lib` directory to the Python path and builds the history workflow
with `dan.program.wujiflow.workflow()`. The exec-loaded sections and host-bound readers see that object as
`codeteam_jj`. Workflow logic takes Git, checkout Git, Wuji, file and clock ports.

`history()` reads the selected manifest on each call. An empty or unset `CODETEAM_MANIFEST` or an absent
history key selects `"ccwuji"`. Unreadable manifests, invalid land tables and unsupported histories raise
`JjError`. The program resolves the executable through `dan.paths.wuji.ccwuji_binary`. The actor and minimum
version come from `dan.model.wuji`. The workflow validates ccwuji answers: `ok` must be a boolean,
`lines` a list of strings when present, and `outcome` a string when present. The separate
`codeteam_ccwuji` helper retains the lenient history adapter. The Wuji adapter supplies
`codeteam_ccwuji(args, cwd, *, actor=ACTOR, key=None, wait=True)` to landing sections.
It runs `ccwuji <args> --json --actor codeteam-land` (no `--actor` when `actor` is
None). A ccwuji answer with `ok` false raises `JjError` (its `answer` attribute, see `JjError`); output that is not a JSON object raises `JjError("ccwuji <first argument> exited <code>: <stderr>")`; a missing ccwuji
`JjError("ccwuji not found")`, a missing `cwd` `JjError("no folder at <cwd>")`. `wuji.require_version(cwd, *, wait=True)`
runs `ccwuji --version --json` (no `--actor`) and refuses a version below `MIN_VERSION`. The ZIT lock files live
in `<repo>/.git/` (`STATE_FOLDER`), or for a git worktree (whose `.git` is a file) in the main repository's common git folder.

- `add_zone_folder`: `"zone/<z>"` runs `ccwuji folder zone <z> <folder>` in `repo`, after `wuji.require_version`; any other
  single revision runs `git worktree add <folder> <revision>` in `repo`. `name`, `paths` and `lock` are not used. A list of zones raises `JjError` naming the
  function and saying "landing sets wait for Wuji's landing and combined integration tests", before any process starts.
- `widen_folder`: decided by the folder's checked-out branch (`git branch --show-current`).
  - On `zone/<z>`: `ccwuji folder refresh <folder>` (sets the zone paths of ccwuji's config and brings the folder to the zone's
    tip). Returns the sparse paths gained; `paths` is not used.
  - On `req/<z>/<name>`: one `ccwuji need` per missing path. The shared `read_folder_record` reads recorded paths. An uncheckable or unreadable `.git` entry or unreadable or invalid Wuji folder record raises `WujiRecordFault`, a `JjError` naming the path and reason, before any need call (SPEC v5.5 §8, Every reader). A missing record, missing gitdir line or empty gitdir target counts as no record. A record that vanishes between the check that it exists and the read counts as missing (`None`), not as a fault (Orc #16823).
  - Any other branch, or none: `JjError`.
- `sparse_list`: `git sparse-checkout list`.
- `remove_folder`: an unknown name is a no-op.
- `resolve_revision` returns (change, commit): a Wuji change ID, or a unique prefix of one, names the squash at
  `refs/wuji/squash/*` (exactly one squash must match, else `JjError("change <prefix> names <n> squashes at
  refs/wuji/squash/, not one")`); `@-` reads as HEAD and `<rev>-` as `<rev>^`, and a bare `@` raises `JjError` before any git call; anything else goes to `git rev-parse`; change is
  the commit's `Wuji-Change-Id` trailer, or the commit ID when it has none; it never raises `Divergent`.
  `current_commit` answers the same way, for a change ID, a prefix or a commit ID only (anything else is a
  `ValueError`).
- `unchanged_since`: `ccwuji rereview`'s `same_patch`. `show`: `git show`; with `approved`, `ccwuji rereview`'s lines.
  `fix_diff`: `git diff`.
- `file_list`: `git ls-tree -r --name-only -z <rev>`; `filesets` given raise `JjError` before any process starts.
- `land`: takes a commit, a change ID or a unique prefix.
- `would_merge`: `ccwuji would-merge`; a conflict returns `MergeCheck(False, files)`.
- `squash_out`: the `Wuji-Change-Id` trailer of `refs/wuji/squash/<z>`, or None.
- `rework`: `ccwuji squash <z> --message=<text>` (one argument; same change ID); `lock` is passed on to `zit_lock`.
- `move_zones` and `fix_folder`: see their bullets below.

- Constants: `GIT = "git"` (found on `PATH` by the process, so one git serves every platform), `LOCK_NAME = "codeteam-folder-add.lock"`, `ZIT_LOCK_PREFIX = "codeteam-zit-"`,
  `SQUASH_PREFIX = "codeteam-squash-"`, `SQUASH_COMMIT_PREFIX = "codeteam-commit-"` (it must not start with
  `SQUASH_PREFIX`: the loop reads every `codeteam-squash-*` file of the state folder as a change-ID record).
- `JjError(Exception)`: every failure of a ccwuji or git call, and a refusal by a function below. It has an optional `answer` attribute
  (None unless set): ccwuji's answer, set when a ccwuji verb refuses and by `rework`'s nothing-to-squash.
- `setup_repo(repo, *, base, remote="origin", run=None, integration=None, zones=None, root_files=(), build_dirs=(), runs_ccjin=True) -> bool`:
  `integration` and `zones` (zone name to its list of paths) are both needed: when either is empty, `JjError("ccwuji init
  at <repo> needs integration and zones")` (naming the one missing) before any call. Otherwise `ccwuji_require_version` in
  `repo`, then `ccwuji init --origin <base> --integration <integration> --remote <remote> --zone <zone>=<path>,<path>...`
  (one `--zone` per entry of `zones`), one `--root-file` per entry of `root_files`, one `--build-dir` per entry of
  `build_dirs` (repo-relative build-output folders), `--require-land approval`, `--require-publish
  <proof>|comments-only|g7-no-new-failure` (`<proof>` is `ccjin-proven`, or `g7-passed` when `runs_ccjin` is False) and
  `--require-hotfix hotfix-tested` in `repo`; then `ccwuji guard install`, and `/.test-record*` is added once to the exclude file git names for `repo`. Returns True when ccwuji's outcome is `"written"`, False for
  `"already-done"`.
- `add_request_folder(repo, zone_folder, folder, name, zone, paths, *, run=None, lock=None, wait=True) -> None`: with `zone` a single
  revision (a str) runs `ccwuji_require_version` in `repo`, then
  `ccwuji folder request <zone without "zone/"> <name> <folder> --paths <path>...` in `repo` (the paths that fit one argv, after collapse); `zone_folder` and `lock` are
  not used. A list of
  revisions is not refused: its first is the zone, and each later one adds `--with <partner>` (its zone without `"zone/"`),
  in order, to the `ccwuji folder request` command; the folder is on ccwuji's branch `req/<zone>/<name>`.
  With a single zone (a str, or a list of one), paths are first collapsed against the zone's tree, read with one `git ls-tree -r --name-only -z <zone>` as given: a folder stands for its files when paths hold every file the tree has under it (the topmost such folder wins). A path under a folder paths list is dropped. A path the tree does not hold keeps its place. Root files never collapse, and order is stable. When that read fails, the paths go as given. With partners there is no read.
  Paths that do not fit one argv go in later batches, each added with its own `ccwuji need <path>` in `folder`. A need
  whose answer says "git could not be run" is run once more. If it fails the same way, Dan first runs `make -C <folder>
  -f <CODETEAM_HOME>/zone/zone.mk zone-clean`. If cleaning fails, the folder is kept and JjError reports the failure.
  Otherwise `ccwuji folder remove <folder> --drop` runs in `repo` (the dropped tip is kept under
  `refs/wuji/dropped/`) and JjError is raised saying the folder was removed. If that remove fails too, the JjError says
  the folder is still there. Any other need failure raises JjError
  saying the folder was made and holds the paths before it. Each such JjError carries the failed need's `answer`. `wait`
  goes to `folder request` and every need.
- `fix_folder` (below, beside `fix_diff`) makes its folder through `add_request_folder`.
- `widen_folder(folder, paths, *, run=None) -> tuple[str, ...]`: adds to `folder`'s sparse set each of
  `paths` it lacks, never removing one. Its callers:
  `zit` (`cmd_zit.py`), `widen_request_folder`, and `widen_zone_folder` (all `bin/land_v55`;
  `widen_zone_folder` is called by `ensure_zone_folder`, `move_zones_onto` and `cmd_squash`). With no
  `require_version`, `git branch --show-current` in `folder` decides: on `zone/<z>`, `ccwuji folder refresh
  <folder>` in `folder` (`paths` is not used), returning the sparse paths (as `sparse_list` lists them) the folder holds
  after it that it did not before; on `req/...`, the paths still uncovered are found by `uncovered_paths` (below) from `sparse_list` and the request's record; each gets one
  `ccwuji need <path>` in `folder`, in order, with no `--actor`, and are returned; a folder whose sparse set holds `.` returns `()` on either branch and runs no `ccwuji need`; on any other branch, or none,
  `JjError("widen_folder: <folder> is on <branch or "no branch">, neither a zone nor a request folder")` before any ccwuji call.
- `uncovered_paths(tree, paths, have, recorded) -> list[str]` (`share/codeteam_jj_uncovered_paths.py`, reached as
  `codeteam_jj.uncovered_paths`): of `paths`, each stripped of surrounding whitespace and a trailing `/`, kept once each in
  first-seen order, those a widen must still hand `ccwuji need` for the folder at `tree`, whose sparse paths are `have`
  and whose request record holds `recorded`. A path is skipped when `have` holds `.` or the path itself. A path
  `recorded` holds, or that lies under a folder `recorded` holds, is skipped too when the folder already checks it out:
  a parent folder of it is in `have`, or it has no `/` and is a file in `tree` (the cone always checks out top-level
  files). A path `recorded` lacks is still handed on, since `ccwuji need` records it on the request.
- `widen_state(folder, *, ports) -> tuple[Path, dict | None] | None` (`lib/dan/zone/widen_request.py`): None when the folder's `.git` is a directory, missing or unreadable, or its first line does not read `gitdir: <git dir>` with a non-empty git dir. Shared's `dan.paths.git.git_dir` reads that line; a relative git dir is taken from `folder` and resolved, and a git dir that cannot be resolved or resolves to `folder` itself is none. None also when the folder is too shallow to have a team root at `folder.parents[2]` or has no land record
  `<team root>/land/wo/<name>.json`. Else the folder's widen record path, `<resolved git dir>/codeteam-widen.json` (a Wuji request folder's record)
  (`{"own_files": [sorted paths], "manifest": <sha256 of the manifest `CODETEAM_MANIFEST` names, or None>, "commit": <`git rev-parse HEAD`>}`,
  written by `widen_request` only after a widen that exits 0), and that record as it would be now (None when the land
  record, the own files or the commit id cannot be read). Own files include committed, changed and untracked paths.
  After a rebase, history starts at the merge base of HEAD and the zone branch, excluding partner histories.
  Joined requests, a missing merge base, a HEAD already in the zone and a partner merge keep the recorded boundary.
- `widen_needed(state, *, ports) -> bool` (`lib/dan/zone/widen_request.py`; reads no environment variable itself): False when
  `widen_state` is None; True when the record now is None, there is no readable widen record, or the record differs
  from the record now (own files, manifest or working-copy commit); else False.
- Seams (each defined in `share/codeteam_jj_<name>.py`, loaded by codeteam_jj like `fix_diff`; each runs one
  ccwuji call with actor codeteam-land unless said otherwise; a ccwuji refusal raises `JjError` with ccwuji's answer on `answer`):
  - `join(..., with_=())`: see `join` below; `with_` names the partners, one `--with` each.
  - `refresh_with(zone_folder, partners=(), *, run=None) -> (merge, ((zone, tip), ...))`: `ccwuji folder refresh <zone_folder>`
    with `--with <zone>` per partner, in order. Returns the merge commit the folder now sits on and each partner zone's tip in it,
    as ccwuji answers them; with no partners the folder goes back to its zone alone and the result is `(None, ())`. It takes no
    lock: the caller holds the zone's ZIT lock.
  - `release_folder(request_folder, *, run=None) -> str`: `ccwuji folder release <request_folder>`. Returns `"released"`
    when the folder was on its partners and now sits on its zone alone, `"not-on-partners"` when it was not on them.
  - `widen_for_run(folder, paths, *, run=None) -> tuple`: `ccwuji folder widen <folder> <path>...`. Records no need (never
    `ccwuji need`). Returns the sparse paths the checkout gained, in `sparse_list`'s order, `()` when none.
  - `narrow_folder(folder, *, run=None) -> tuple`: `ccwuji folder narrow <folder>`. Takes no paths; sets the checkout back
    to the paths the folder's record asks for (dropping what `widen_for_run` added) and returns the checkout after it, as ccwuji
    answers it in `paths`.
  - `fold_fix(repo, zone, request, *, message=None, run=None, lock=None) -> (Squash, zone_move | None)`:
    `ccwuji squash <zone without "zone/"> --fix <request>` in `repo` (with `--message=<message>` when given), under
    `zit_lock(repo, zone)`. The squash keeps its change ID and gets a new commit; `zone_move` is ccwuji's answer of how the zone
    moved, or None. The S-2 record and the commit record are written from ccwuji's answer, and not written when ccwuji refuses. A `zone-paused` refusal is settled through `ccwuji status` and `ccwuji resolve --actor codeteam-land` in `paused_folder` when every paused file is a receipt, then the verb runs again. Otherwise it raises `<refusal>; conflicted files: …`. If the settle fails, it raises `<refusal>; the receipts were not settled: ccwuji resolve left the zone paused in <folder>`.
  - `save_paths(folder, paths, sentence, *, run=None) -> tuple`: `ccwuji save <sentence> --path <path>...` in `folder`, with
    no `--actor`. `paths` are plain paths, never revsets. Returns `((path, change), ...)` from ccwuji's `saved` list, `()` when
    ccwuji answers `unchanged`. A refusal's answer carries `refused_paths`.
- `remove_folder(cwd, name, *, run=None) -> None`: raises `ValueError` for an empty `name`, then runs
  `git worktree list --porcelain` in `cwd`; the one worktree on a branch
  `refs/heads/req/<zone>/<name>` is removed with `ccwuji folder remove <path>` in `cwd`, and nothing else runs. With none,
  nothing is removed. With more than one, `JjError("request folder <name> is held by more than one zone: <paths>")`
  and nothing is removed. A Wuji request folder is a git worktree in cone sparse mode, where `git status` does not list files outside the cone.
- `zit_lock(repo, zone, *, lock=None)`: a context manager holding the zone's integration-test lock, a blocking
  exclusive lock on `<repo>/.git/codeteam-zit-<zone>.lock` (for a git worktree, in the main repository's common git folder), the zone name percent-encoded
  (`urllib.parse.quote(zone, safe="")`, so `team/zone-a` gives `codeteam-zit-team%2Fzone-a.lock`). The coordinator
  holds it while the zone's integration tests run (G4). Squash, rework, withdraw, fold and docs-land take it, then the zone's change lock inside it. Join does not take it and never waits for a running ZIT. `move_zones` tries the ZIT lock and then the change lock without waiting, reporting a zone whose lock is held as `"later"`. Empty `zone` raises `ValueError("a zone name is required")`; a `repo` with no `.git` folder (or a worktree whose common git folder git cannot name) raises
  `JjError("no git repository at <repo>")`. `lock` replaces the lock: a callable taking that path and
  returning a context manager. Runs no ccwuji or git command, except `git rev-parse --git-common-dir` for a worktree.
- `change_lock(ports, team, zone, *, wait=True)` (`dan.landing.moves.change_lock`): an exclusive lock on `<team dir>/v55-change-<zone>.lock`. Join holds the locks for its zone and each partner zone; squash, fold, squash-withdraw, zone moves and docs-land hold the zone's lock. ZIT holds it for its start and end folder steps, inside the ZIT lock. With `wait=False`, a held lock raises `BlockingIOError`.
- `zit_try_lock(repo, zone, *, lock=None)`: a context manager holding the zone's ZIT lock (the same
  `<repo>/.git/codeteam-zit-<zone>.lock` file as `zit_lock`, the zone percent-encoded as there) only if it is free.
  With the default lock it never waits (a non-blocking exclusive lock); when another holder has the lock it
  raises `JjError` naming the zone ("the ZIT lock of zone <zone> is held by another holder"). As `zit_lock`, empty
  `zone` raises `ValueError("a zone name is required")` and a `repo` with no `.git` folder raises
  `JjError("no git repository at <repo>")`, both before any lock is taken. `lock`, when given, replaces the
  non-blocking lock: a callable taking the lock file's path and returning a context manager that yields True when the
  lock is taken and False when another holder has it, as the default does. Defined in
  share/codeteam_jj_zit_try_lock.py, loaded by codeteam_jj like `fix_diff`.
- `JoinResult(status, conflicts, warning=None)`, `Squash(change_id, commit_id, conflicted)`, `MergeCheck(clean, paths)`: frozen
  dataclasses. `JoinResult.status` is `"joined"`, `"moved"` or `"conflicted"`; `conflicts` maps the conflicted
  commit's ID to a tuple of its conflicted paths.
- `join(repo, request_folder, request, zone, *, run=None, lock=None, source=None, with_=()) -> JoinResult`: G3. Raises `ValueError` for an empty `request` (`"a request revision is required"`) or `zone`, after which `request` is only checked non-empty; `source` is not used, so the
  call is the same with or without it. Under the caller's lock (the landing tool passes a null lock and holds the zones' change locks), `ccwuji join` in `request_folder`, with no `--actor`
  and one `--with <name>` per name in `with_`, in order. ccwuji's outcome `"rebased"` returns `"moved"`, any other ok outcome `"joined"`;
  ccwuji's conflicted answer returns `"conflicted"` with `{<commit>: (<files>...)}`, unless only ccjin receipt files conflicted: `settle_receipts` then takes the zone's version of each (as the zone holds it, `git show <zone>:<file>`) and the join answers `"moved"` with no conflicts; any other ccwuji refusal raises `JjError`. `settle_receipts(repo, folder, onto, *, run, actor=None)`: `actor` is passed to `ccwuji resolve`; a zone folder's resolve requires one, and join's passes none.
  After an ok answer (not the settled-receipts `"moved"`) the zone folder is reset to its HEAD under the same lock (`git reset -q --hard HEAD`, since ccwuji moves the zone's branch without updating the folder that has it checked out); a failed sync leaves the outcome standing and puts the error's text in `JoinResult.warning`.
  `"joined"` has already moved the zone, so a caller keeping SPEC v5.5 §17 step 3 has G1 passed in the `--with` request folder before it calls `join`; `"moved"` moves nothing on the zone. Defined in share/codeteam_jj_join.py, loaded by codeteam_jj like
  `fix_diff`.
- `squash(repo, zone_folder, origin, zone, message, *, run=None, lock=None) -> Squash`: Stage 4's squash
  with S-2 (team/settled.md). Raises `ValueError` for an empty `origin`,
  `zone` or `message`. Under `zit_lock(repo, zone)`,
  `ccwuji squash <zone without "zone/"> --message=<message>` in `repo` (ccwuji keeps the squash at
  `refs/wuji/squash/<zone without "zone/">`); `zone_folder` and `origin` are used only when ccwuji refuses with a conflict only on ccjin receipt files, which is settled on the zone as `origin` holds them (`_ccwuji_squash_settled`) before the squash is made again. A `zone-paused` refusal is settled through `ccwuji status` and `ccwuji resolve --actor codeteam-land` in `paused_folder` when every paused file is a receipt, then the verb runs again. Otherwise it raises `<refusal>; conflicted files: …`. If the settle fails, it raises `<refusal>; the receipts were not settled: ccwuji resolve left the zone paused in <folder>`. ccwuji's
  outcome `"nothing-to-squash"` raises `JjError("zone <zone> has nothing to squash since its origin")`; any ccwuji refusal
  raises `JjError`; neither writes a record. Otherwise it writes the S-2 record (`<repo>/.git/codeteam-squash-<zone>`,
  `.git` being the state folder) and the commit record from ccwuji's `change_id` and `commit`, and returns
  `Squash(<ccwuji's change_id>, <ccwuji's commit>, False)`.
  The commit record: `<state folder>/codeteam-commit-<zone>` (`SQUASH_COMMIT_PREFIX`; the zone name percent-encoded as
  for the lock) holds `<change_id> <commit_id>` and a newline, written atomically (`_record_commit`,
  share/codeteam_jj_record_commit.py, through `_write_record`, share/codeteam_jj_write_record.py: a temp file whose name starts with `.` in the same folder, then `os.replace`). It
  is written by `squash`, `rework` (the S-2 record is never rewritten) and `fold_fix`; `codeteam_jj.withdraw` clears it
  with the S-2 record.
- `squash_out(repo, zone_folder, origin, zone, *, run=None) -> str | None`: whether the zone has a squash
  out, and which (S-2, team/settled.md). `zone` is the zone bookmark name, the
  same string given to `squash`, `rework` and `withdraw` (codeteam-land passes `zone/<zone>`). Raises
  `ValueError("an origin revision is required")` for an empty `origin` and `ValueError("a zone name is required")` for
  an empty `zone`. Runs `git for-each-ref` of
  `refs/wuji/squash/<zone without "zone/">` in `repo`, returning that commit's `Wuji-Change-Id` trailer, or None
  when the ref lists nothing; `zone_folder` and `origin` are not used (`origin` only checked non-empty). It never raises `Divergent`. Takes no lock: a caller that acts on the answer holds `zit_lock(repo, zone)`
  across the check and the act, and then passes `lock=lambda path: nullcontext()` to `squash`, `rework` or `withdraw`, since the
  lock is not re-entrant.
- `squash_recorded(repo, zone) -> str | None` (share/codeteam_jj_squash_recorded.py): the change ID in the zone's S-2 squash
  record, the one `squash` writes. Unlike `squash_out`, it answers while the squash is out and after it has published; None for no
  record, a blank one, or after a withdraw has cleared it. `zone` is the zone bookmark name, as for `squash_out`. Reads only the
  record file `codeteam-squash-<zone>` (percent-encoded as for the lock) in `.git` (not refs/wuji/squash): no ccwuji call and no lock; for a git worktree it first runs one `git rev-parse` to find the common git folder.
- `withdraw(repo, zone_folder, origin, zone, *, run=None, lock=None, keep=None) -> Squash`
  (share/codeteam_jj_withdraw.py): takes the zone's squash back out of review (S-25). After the
  `ValueError`s for an empty `origin` or `zone`: under `zit_lock(repo, zone)`, `git rev-parse
  refs/wuji/squash/<zone without "zone/">` in `repo` (failing: `JjError("zone <zone> has no squash to withdraw")`),
  `keep(<that commit>)` when given, then `ccwuji withdraw <zone
  without "zone/">` in `repo`, after which it clears the S-2 and commit records. Returns `Squash(<ccwuji's
  change_id>, <that commit>, False)`; `zone_folder` is not
  used and `origin` only checked non-empty.
- `show(cwd, change_id, *, approved=None, run=None) -> str`: G5's read. Empty
  `change_id` raises `ValueError` before any call. The change's commit is `resolve_revision`'s; then `git show <commit>`, or with `approved` (the commit ID Kong approved)
  the lines of `ccwuji rereview <approved> <commit>` joined by newlines: only what changed since.
- `unchanged_since(cwd, change_id, approved, *, run=None) -> bool`: the S-3 test (team/settled.md). True when
  `ccwuji rereview <approved> <commit>` answers `same_patch`, so a squash
  moved by a rebase with no change in content keeps its approval. Empty `change_id` or `approved` raises
  `ValueError` before any call. For `land-change` and `approve` it is the first of two keeps; the second is the
  approval's recorded fix (`kept_approval`; see "The approval and its recorded fix" under bin/codeteam-land).
  `land-change` also uses it from an approval's `reviewed` commit to hold the landing while Kong's fix is not folded.
- `fix_diff(cwd, reviewed, fix, *, run=None) -> str`: the text of Kong's fix before he folds it: `git diff <reviewed> <fix's commit>`, with the commit from `resolve_revision`'s read. Empty `reviewed` or `fix` raises `ValueError("a reviewed commit and a fix revision are
  required")` before any call. Defined in share/codeteam_jj_fix_diff.py, loaded by codeteam_jj like `sparse_list`.
- `file_list(repo, rev, *, run=None, filesets=()) -> list[str]`: the paths revision `rev` holds, each as the
  revision writes it, in the order `git ls-tree -r --name-only -z <rev>` lists them (run in `repo`; with `-z` git does not quote unusual paths), with empty entries dropped. Reads the revision, not the
  folder. `filesets` given
  raise `JjError("file_list <rev> with filesets <filesets>: ccwuji has no fileset read")` before any process starts. A
  failing git raises `JjError`. Defined in share/codeteam_jj_file_list.py, loaded by codeteam_jj like `fix_diff`.
- `current_commit(repo, revision, *, run=None, retry="fix-folder") -> tuple[str, str]`: the full change ID
  `revision` names and that change's commit, as `(change, commit)`. `revision` is a change ID or a
  prefix of one (letters k-z only) or a commit ID (hex only); anything else, the empty string included, raises
  `ValueError` before any call. It
  answers as `resolve_revision` does (`_ccwuji_commit`): a change ID or
  prefix must match exactly one squash at `refs/wuji/squash/*`, else `JjError("change <prefix> names <n> squashes at
  refs/wuji/squash/, not one")`, and it never raises `Divergent`, so `retry` is not used. It rewrites
  no change and no folder.
  Defined in share/codeteam_jj_current_commit.py, loaded by codeteam_jj like `fix_diff`.
- `fix_folder(repo, parent, revision, paths, *, run=None, lock=None) -> tuple[str, str, Path, str]`: Kong's
  fix folder, made as a request folder is, on the zone whose squash carries the change `revision` names, returned as
  `(change, commit, folder, name)` with the full change ID, `name` `fix-<first 12 letters of the change>` and
  `folder` `<parent>/<name>`. It resolves `revision` with `current_commit`, whose
  refusals pass through; an existing `folder` then raises `JjError` naming it; none of them adds anything.
  The folder is a ccwuji request folder of the zone whose squash carries the change (a refusal unless exactly one does),
  on that zone's tip, the returned commit is the folder's HEAD, and `lock` is not used; `remove_folder` removes it
  (`ccwuji folder remove`; it runs no `ccwuji save`), and `rework` folds the fix back, which `unchanged_since` reads
  by `ccwuji rereview` and `show` by `git show` (`ccwuji rereview`'s lines given `approved`). Defined in
  share/codeteam_jj_fix_folder.py, loaded by codeteam_jj like `fix_diff`.
- `resolve_revision(cwd, revision, *, run=None) -> tuple[str, str]`: a revision's full change ID and current
  commit ID. Empty `revision` raises `ValueError("a revision is required")` before any call. It runs no `require_version`
  (`_ccwuji_commit`): a change ID or prefix must match exactly one squash at `refs/wuji/squash/*`, else `JjError("change
  <prefix> names <n> squashes at refs/wuji/squash/, not one")`.
- `commit_of(repo, revision, *, run=None) -> str`: the full commit ID `revision` names in `repo`, or `""` when git names no single commit (unknown, ambiguous, or `repo` not a repository). A bare `@` is `""` without running git (git would read it as HEAD). Otherwise one `git rev-parse --verify -q <revision>^{commit}` in `repo`, its stripped stdout on exit 0; `run`, when given, stands in for `subprocess.run`. `FileNotFoundError` (git missing, or `repo` not a folder) comes from that call. Defined in share/codeteam_commit_of.py (`import codeteam_commit_of`).
- `put_folder_on(folder, revision, *, run=None) -> None`: brings a zone folder to its own zone's tip. Empty `revision` raises `ValueError("a revision is required")` before any call. Takes no lock.
- `would_merge(cwd, integration, squash, message, *, run=None, partners=()) -> MergeCheck`: whether the squash, with each
  partner in order, would merge onto integration (G5, SPEC v5.5 §7.3). Empty `integration`, `squash` or `message` raises `ValueError` before any call. Runs
  `ccwuji would-merge <squash> --with <partner>...` in `cwd`; no branch moves, and `integration` and `message` are not used. Returns `MergeCheck(True, ())`, or
  `MergeCheck(False, <paths>)` on ccwuji's `conflict` refusal; any other refusal raises `JjError`.
- `rework(repo, zone_folder, origin, zone, *, run=None, lock=None, message=None) -> Squash`: remakes the zone's
  squash from the zone's tip (§7.4, S-2) and, given a `message`, uses it as the squash's text; with none, the text of the current squash (its paragraphs
  before ccwuji's request lines and trailers).
  Raises `ValueError("an origin revision is required")` for an empty `origin`, `ValueError("a zone name is
  required")` for an empty `zone`, and `ValueError("a rework message must not be empty")` for a `message` that is empty
  or only whitespace, before any call. Under `zit_lock(repo, zone)`: a zone with no `refs/wuji/squash/<zone without "zone/">` raises `JjError("zone <zone> has no squash to rework")`; then
  `ccwuji squash <zone without "zone/"> --message=<text>` in `repo` as `squash` runs it (same change ID, new commit when the zone or the text
  changed; `zone_folder` and `origin` are used only to settle a conflict on receipt files only, as `squash` does; a `zone-paused` refusal is settled as `squash` settles it).
  ccwuji's nothing-to-squash answer raises `JjError("zone <zone> has nothing to squash since its origin")` with that
  answer on its `answer` and no record written; otherwise the commit record is written from ccwuji's `change_id` and `commit`, and the S-2 record is not rewritten. Returns
  `Squash` with the same change ID, never conflicted, so a new approval is needed whenever the commit ID changed. `FoldersOpen` and `Divergent` are not raised.
- `Landing(landed, position, conflicts, resolved, settled=())`: a frozen dataclass. `landed: bool`; `position: str | None`, the
  integration branch's commit ID after a landing, else None; `conflicts: tuple`, the paths left conflicted;
  `resolved: tuple`, always `()`: ccwuji's answer names no paths it resolved; `settled: tuple`, the receipt files ccwuji's land settled (its answer's `settled`, ccwuji 0.9.3), `()` on a conflict or when the answer has none.
- `land(repo, cwd, integration, squash, message, *, run=None) -> Landing`: lands the squash on integration
  (G6, §8.1, §14.2). Empty `integration`, `squash` or `message` raises `ValueError` (`"an integration revision is
  required"`, `"a squash revision is required"`, `"a merge message is required"`) before any call. `squash` is resolved to a commit by `_ccwuji_commit` (a commit, a Wuji change ID, or a unique prefix
  of one, which names its squash at `refs/wuji/squash/*`; else `JjError("change <prefix> names <n> squashes at
  refs/wuji/squash/, not one")`). Then `git rev-parse --verify refs/heads/<integration>^{commit}` in `cwd`; a failed read raises
  `JjError("integration <integration> could not be read, so nothing was landed: <git's error>")` and nothing lands. Then `ccwuji land <commit>` in `cwd` (only the integrator runs this step);
  `repo` is not used and `message` is only checked non-empty. Success returns `Landing(True, <ccwuji's integration commit>, (), (), <ccwuji's settled files>)`; ccwuji's
  outcome `"conflict"` returns `Landing(False, None, <ccwuji's files>, ())` and nothing lands; any other ccwuji refusal raises
  `JjError`, with ccwuji's answer on `answer` and its text ending, from a second read of `refs/heads/<integration>`, in
  `"; integration did not move (still at <before>)"`, `"; integration moved from <before> to <after>"`, or
  `"; integration's position is unknown (was <before>): <git's error>"` (with no evidence key in the repo config, ccwuji refuses with exit 3, "no evidence rule is set").
- `reset_integration(cwd, integration, origin, *, run=None) -> str`: puts integration back on origin after
  a failed landing (G7, §8.3). Empty `integration` or `origin` raises `ValueError` before any call. Runs
  `git rev-parse <origin>` in `cwd` first; when origin does not resolve, `JjError("origin <origin> does not resolve, so nothing was backed out: <git's error>")` and no back-out.
  Then `ccwuji back-out` in `cwd`; when it fails, `JjError("<ccwuji's error>; integration is at <commit>")` from
  `git rev-parse --verify refs/heads/<integration>`, or ending `"; integration's position could not be read: <git's error>"`, with ccwuji's answer on `answer`.
  On success, returns ccwuji's integration commit when it equals origin's, else `JjError("ccwuji back-out left integration at <position>, not at <origin> (<commit>)")`.
  `integration` is used for the empty check and the position read after a failed back-out.
- `PublishRefused(JjError)`: attributes `base`, `expected`, `position` and `checked_out`, a tuple of worktree paths,
  empty for an origin-moved refusal. With paths, the message names the checked-out base and gives a
  `git -C <path> switch --detach` step for each path, then says to repeat. Otherwise the message is
  `"base <base> is at <position>, not <expected>; nothing moved"`.
- `FoldersOpen(JjError)`: defined for callers outside this module (`codeteam_jj_folders_open.py`); no function on this page raises it. Attribute `folders`, a tuple of the open folders' workspace names; message
  `"zone <zone> has folders open on the commits it would rewrite: <name>, <name>; it waits until they have joined and zit has passed"`.
  A caller that catches `JjError` catches it too.
- `Divergent(JjError)`: defined in share/codeteam_jj_divergent.py, which codeteam_jj loads at import
  as `codeteam_jj._divergent`; `codeteam_jj.Divergent` is the same class. No function on this page raises it: `rework`, `move_zones`, `current_commit` and `squash_out` never do. `Divergent(change_id, commits, retry="squash", safe=None)`;
  attributes `change_id`, `commits`, a tuple of the commit IDs, `retry`, the command the message tells
  the operator to run again, and `safe`, the commit ID safe to drop or None. A caller that catches `JjError` catches it too.
- `publish(cwd, base, integration, expected, *, run=None) -> str`: moves the base branch to integration
  (G8, §8.4, S-1). `expected` is the full commit ID the caller last recorded for the base. Empty `base`,
  `integration` or `expected` raises `ValueError` before any call. Runs `git rev-parse <base>` in `cwd` (`PublishRefused` before any write when that is
  not `expected`); `ccwuji publish` in `cwd` (only the integrator runs this step; it refuses with exit 3, "no evidence rule is set", when the repo config has no evidence key), which pushes the base to origin, then moves the local base onto integration (moot fact a0747280, SPEC v5.5 §8 step 4): plain `ccwuji publish` applies today, as for a `develop` base with a Backporter; a team whose published branch is itself the gated one, such as codeteam-jj, is to get `ccwuji publish --no-push` when its turn to switch comes; then `git rev-parse <integration>` and `git rev-parse <base>` again
  (`PublishRefused` when the base is not at integration's commit). Returns integration's commit.
- `ZoneMove(status, conflicts, squash, squash_commit, error)`: a frozen dataclass, one zone's result of
  `move_zones`. `status` is `"moved"`; `"later"` (the zone's ZIT lock is held, or ccwuji or a rereview answered busy: nothing ran for it, it moves at a later
  call); `"conflicted"` (ccwuji left the zone in place: its
  replay conflicts; a zone ccwuji found already paused in its folder is `"conflicted"` with `conflicts` `{}`; its files are in `ccwuji status` there); `"refused"` (ccwuji's after-publish refused with exit 3, for a reason other than a busy op-log or a held lock, and did not move the zone; `error` carries ccwuji's text); or `"failed"` (a `JjError` in
  this zone; the next zones still run). (`"requests"` is no longer answered.) `conflicts` maps the commit whose replay conflicts to its files (`"conflicted"`), or the old squash commit to the files ccwuji names (`"moved"` with `squash` `"conflicted"`); a `"failed"` zone keeps either when ccwuji stopped its folder; empty otherwise. `squash` is None (no squash out: none, or it is on origin or gone; also a zone left in place, or answered current with its squash still out and left alone, its approval standing), `"unchanged"` (S-3 holds: the caller
  re-records the approval against `squash_commit`), `"changed"` (the interdiff is not empty: Kong reviews it
  unless `kept_approval` keeps the approval, which it does when the only change since the commit he reviewed is his
  recorded fix),
  `"conflicted"` (the re-squash conflicted: back to the zone) or `"pending"` (a squash is out but no
  approved commit was given for the zone). `squash_commit` is the squash's commit ID after the move, or None.
  `error` is the `JjError` text when `status` is `"failed"`, ccwuji's refusal text when it is `"refused"`, else None.
- `move_zones(repo, origin, folders, *, approved=None, run=None, try_lock=None, published=None, closed=None) -> dict`: moves every zone
  onto origin after a publish (§9.2, §9.3, S-2, S-3). `folders` maps each zone name to its folder; `approved` maps a
  zone name to the commit ID Kong approved for its pending squash; `published` is required (the zone the landing published, as `zone/<z>`; a missing one raises
  `ValueError("the published zone is required")` after the two ValueErrors below) and one `ccwuji after-publish <published> --move <z>...` moves the published zone and every zone of `folders` whose ZIT lock is free, all those locks held across the call; `closed` is not used (`ccwuji after-publish` takes no folder argument). Raises `ValueError("an origin revision is required")` for an empty `origin`,
  `ValueError("a zone name is required")` for an empty zone name. A zone answered moved or current is `"moved"`, one left in place is `"conflicted"` (its squash as it is; a zone ccwuji found already paused in its folder is `"conflicted"` with `conflicts` `{}`, its files in `ccwuji status` there), a
  zone ccwuji did not move is `"failed"` with `ccwuji after-publish did not move zone <z>` (ccwuji's refusal appended when ccwuji
  refused), or `"refused"` instead of `"failed"`, with the same text, when ccwuji's after-publish answered with a refusal (exit 3) that is neither busy nor a held lock, a zone whose folder ccwuji refused or failed is `"failed"` with ccwuji's refusal text, and while the published
  zone's ZIT lock is held every zone is `"later"` and ccwuji does not run. A zone answered moved whose squash is out
  (`refs/wuji/squash/<z>` not in origin) is re-squashed with `rework` (same change ID and message text, the commit record written; `squash` `"pending"` without an
  approved commit, else `"unchanged"` or `"changed"` by `ccwuji rereview`'s same_patch, `"conflicted"` when the re-squash
  conflicts, None when ccwuji has nothing to squash); a zone answered current is re-squashed the same way
  only when its squash's parent (refs/wuji/squash/<z>^) is not origin's commit, else its squash is left alone
  (`squash` None though the squash is still out: one made on origin's commit keeps its approval), and a current zone whose squash has an approval for another commit gets only `ccwuji rereview` of the approved commit against it. Nothing waits: when `after-publish` answers busy every zone is `"later"`, and a busy rereview
  leaves its zone `"later"`. An `after-publish` that fails because a request folder it walked has vanished is called again once at once; a second such failure
  leaves each zone in the call `"failed"` with ccwuji's error, which names the folder. Returns a dict of zone name to `ZoneMove`, in
  `folders` order.

A git call (`_git`) runs `[GIT, ...]` as `run(argv, cwd=str(cwd), env=dict(os.environ), capture_output=True, text=True, stdin=subprocess.DEVNULL)`; `run` defaults to
`subprocess.run` looked up at call time. Errors, all `JjError`: a
missing git gives `"git not found"`; a missing `cwd` folder gives `"no folder at <cwd>"`; a non-zero exit gives
`"git <first two args> exited <code>: <stderr>"` (stderr stripped). `_git` runs `rev-parse`, `for-each-ref`, `log`, `show`, `diff`, `branch --show-current`,
`worktree add`, `worktree list --porcelain`, `ls-tree`, `rev-list` and `sparse-checkout list`, with the same keyword arguments, `env` and errors.

### bin/land_v55/cmd_squash_withdraw.py: withdrawing a squash (settled S-25)

- codeteam-land's `squash-withdraw` passes a `keep` that, in one hold of the approvals lock (`approvals_lock`), refuses
  (exit 5) a commit already on the base branch (`commit_on_base`) or saves the withdrawal record, then writes
  `refs/archive/squash/<change ID>` (`git update-ref`), so the squash's commit is kept before `ccwuji withdraw` deletes the squash's own ref
  (the withdrawn commit stays reachable under that ref). A failed update-ref exits 1 with `squash-withdraw <zone>: could
  not keep <commit> as <ref>: <git stderr>; nothing is withdrawn: <change ID> is still out and its review stands;
  withdraw again`, removing the withdrawal record and leaving the squash out and its approval; a rerun finishes.

### bin/land_v55/seed_folder.py: a Ting index for v5.5's folders (S-59)

- `seed_folder(team, folder, wait=True) -> None`: gives a folder a Ting index where `ccting` is installed, and does
  nothing otherwise. Best effort, never raises.
- `integration_folder` (`bin/land_v55/integration_folder.py`) seeds `<root>/jj-integration` on every call, without
  waiting: all three of its callers hold the landing lock (`team.dir/lock`) and no ZIT lock. Every
  call first runs `ensure_ccwuji_repo` (`bin/land_v55/ensure_ccwuji_repo.py`; a no-op once `ccwuji-setup.json` is written). The folder is made on first use as a git worktree on the integration branch.
- Once `setup_repo` has returned, `ensure_ccwuji_repo` unsets codeteam's config hook (`hook.codeteam-land.event` and
  `.command`), so Wuji's guard is the one guard; the guard script file stays. A key already unset is fine; any other failure
  stops the setup, naming the key, with no marker.
- `folder_lock_path(team)` (`bin/land_v55/folder_lock_path.py`): the library's folder lock in the repository's `.git` (the common git folder for a worktree); `ensure_zone_folder` takes it.
- `ensure_zone_folder` (`bin/land_v55/ensure_zone_folder.py`) seeds `<root>/zwt/<zone>` on every call, after its
  folder lock is released and after prepare, with the wait: its caller, v5.5's `wo-cut`, holds no lock. An existing
  zone folder is first widened to the zone's paths, its deps', root_files and the `conftest.py` files above them (`widen_zone_folder`) under that folder lock, with the zone's
  ZIT lock and change lock tried without waiting (either held: no widen); best effort, a failure is one stderr line and the cut goes on. With `wait=True` (`wo_cut_folder` and, for `zit`, `existing_zone_folder` pass it; the other callers use the default `wait=False`), an add or widen that ccwuji refuses because its folders lock is held is retried every 2 s with no deadline (`ccwuji_folder_retry`) instead of failing the add or printing `not widened`. Then,
  on every call, made folder or reused, and after that lock is released and before prepare, the manifest's
  `[root_links]` are put beside the folder (in `<root>/zwt/`); a link that already exists is kept, and a target's
  `{root}`, `{home}` and `~` expand as v1's `Team.expand` (`bin/land_v55/session/manifest/_TeamPaths.py`) does.
- Both seed on every use, not only on creation, so a folder made without an index gets one the next time it is
  used. `wo-cut`'s git path keeps its own seed in `bin/codeteam-land`.

### bin/codeteam-land prepare: [land] prepare in v5.5's folders

- `prepare(team, tree) -> None` (`bin/codeteam-land`) does nothing without `[land] prepare`. Otherwise it hashes
  `<tree>/<[land] prepare_key>` (default `package-lock.json`; `none` when the file is absent) and, when the digest
  differs from the mark `codeteam-prepared`, runs the command (shell, cwd the tree, the team's environment), then
  writes the digest to the mark. The mark lives in the tree's git dir (`rev-parse --path-format=absolute --git-dir`). An exclusive lock on `codeteam-prepare.lock` beside the mark covers the check, the run and the
  write, so two cuts never run it in one folder at once. A failed command exits 1 with
  `prepare failed in <tree>: <last 500 characters of its output>` and writes no mark.
- `ensure_zone_folder` runs prepare in `<root>/zwt/<zone>` on every call, after its folder lock is released and
  before the Time Machine mark and the seed: once when the folder is made, again whenever the prepare_key file has
  changed. A failure refuses the cut before its record is written.
- `wo_cut_folder` (v5.5's `wo-cut`) calls `clone_build_output` (`bin/land_v55/clone_build_output.py`) in the new
  request folder after the add, then runs prepare there, before the Time Machine mark. `clone_build_output` clones
  the zone folder's `DerivedData` and `cargo-target` (those that are folders there and absent in the request folder)
  with `clonefile(2)`, so build output takes no new space until written. Where the volume cannot clone, or a
  clone fails, the failed clone is removed and the folder starts without it. When at least one clone succeeds, each
  file in the request folder that is byte-identical to the same file in the zone folder then takes the zone folder's
  mtime (`source_mtimes`, `share/codeteam_source_mtimes.py`), so the cloned build output is not older than the
  unchanged sources, and cargo, where the zone folder's build is current, does not rebuild unchanged crates. Files
  under `.git`, `cargo-target`, `target`, `DerivedData`, `.build` and `node_modules` keep their own mtimes,
  and files that differ keep their checkout mtime. A failed prepare exits 1 with the
  record and folder left in place;
  `codeteam-land <m> folder-remove <wo> --force` retires them. `folder-remove <wo>` with no live record also removes
  the folder of a retired record (`<wo>.retired.json`) not yet removed, and records `removed_by` and `folder_removed`
  in it. A folder with no `.git` entry goes to folder-remove's gone-workspace
  route, with or without `--force`. It is deleted only when its top level holds just generated entries: `.pytest_cache`,
  `__pycache__`, `.codegraph`, a folder named in shared's build output list
  (`dan.paths.build_output_dirs`, the build output `make zone-clean` removes when it holds no git-tracked file), or `.test-record*` files; a live record then moves to `<wo>.retired.json` with `removed_by` "folder-remove". Otherwise the
  folder is kept, and the live record becomes `<wo>.retired.json` with `retired` and `retired_reason` and no
  `removed_by`. It dies, changing nothing, for a folder outside `wo/`, or when the guard
  file cannot be read.
- Not run by `widen_request_folder` (zone-tool runs folder-widen through `widen_request`, whose own rules decide) or `integration_folder`.
  `wo-cut`'s git path calls prepare as before.

### bin/codeteam-land folder-widen: a v5.5 request folder widened on use

- **`codeteam-land <m> folder-widen <wo> --tree <path> [--check]`** (`bin/land_v55/cmd_folder_widen.py`) exits 0 with no
  output for a team without `[land] enabled = true` or a `<wo>` with no record, and exits 2 with one line
  when the record has no `workspace` or its `tree` does not resolve to `<path>`. Otherwise it calls `widen_request_folder` and prints
  `<wo>: folder widened: <path>, ...` when paths were added or, when none are added,
  `<wo>: nothing to widen: checked <n> paths (...)`; a `JjError`, without `--check`, is `folder-widen <wo>: <error>` on stderr,
  exit 1. It makes no `land/` folders and takes no land lock (the folder is its lead's own, and the widen only adds). A busy ccwuji folders lock is waited for, with no deadline, one stderr line `folder-widen <wo>: waiting for ccwuji's folders lock: <lines>`; other failures exit 1 as before.
  With `--check` it writes nothing to the request folder or its record: it computes the same target as the widen
  (`request_folder_target`, `bin/land_v55/request_folder_target.py`, which `widen_request_folder` also calls) and compares it with the
  folder's sparse set, stripped and ordered as the widen's comparison is. It exits 0 when nothing is missing, or when the sparse set holds `.`
  (`<wo>: nothing missing: checked <n> paths`), 1 when paths are missing (`<wo>: paths missing: a, b` on stdout), 2 on the argument
  refusals above, 3 when it could not check (a `JjError`, a `ValueError` or an OS error; `folder-widen <wo>: <error>` on stderr) and 5 on
  a refusal in the target read.
- **`widen_request_folder(team, rec) -> tuple[str, ...]`** (`bin/land_v55/widen_request_folder.py`) widens
  `rec["tree"]` to `request_folder_target(team, rec)` and returns the sparse paths the folder holds after the widen that it did not before, in `sparse_list`'s order. `request_folder_target` is `zone_folder_paths(team, rec["zone"], own, at=<the folder's HEAD commit>)`, where `own` is the record's `cut_paths` (the zone's owns when None) plus its `paths`, and a record without `cut_paths` (cut before it was kept) gives its `paths` alone, kept to the paths that commit has (`.`, its files and their parent folders), so neither the widen nor `--check` asks `ccwuji need` for a path gone from the repo, or lists it as missing, then `generated_targets(team, rec)`. `zone_folder_paths` gives, for an orc folder with no own paths or with "." among them, `.`, else `own` (the zone's paths when empty) and, for a non-orc zone given own paths, the zone's owned test paths (owns entries with a tests path part), its
  current deps' paths, root_files and, on a ccjin team, the lane's `jin.toml` (`<lane path>/jin.toml`; none for a lane at the root, and only when the commit tracks it), with globs expanded, then every `conftest.py` the commit tracks from the root down to each path's parent folder; it dies when nothing matches. So a request
  folder gains the zone's owned test paths, root_files and deps entries and any file matching `cut_paths` or the zone's owns that joined since its cut, the `conftest.py` files above its paths, and the generated files its changed inputs give: `generated_targets`
  (`bin/land_v55/generated_targets.py`) lists the repo files outside its paths that a changed input of the manifest's
  `[land] generated` table makes, past the zone's walls and not owned by the orchestrator (SPEC v5.5 §18 item 2). While ccwuji refuses the widen because its folders lock is held, it retries every 2 s with no deadline (`ccwuji_folder_retry`), and the paths returned are all those added across the tries. When the widened paths differ from `rec["paths"]`,
  the record takes them and is saved after the widen returns; a failed widen saves nothing.
- **`widen_zone_folder(team, zone, folder, *, paths=None, raise_errors=False, wait=False) -> None`** (`bin/land_v55/widen_zone_folder.py`) widens
  `folder` to `zone_folder_paths(team, zone)` read at `zone/<zone>`'s commit, best effort: it only adds paths, so a `JjError` prints `zone folder <zone> not widened: <error>` and a refusal
  of `zone_folder_paths` (the zone's paths match nothing) prints `zone folder <zone> not widened`, both on stderr, and
  the caller goes on. It tries the zone's ZIT lock and change lock without waiting, skipping the widen silently if either is held (zit widens when it starts). `paths` are zone folder paths the caller already walked, used as given. `raise_errors=True` lets a `JjError` propagate (after the ZIT lock is released) instead of printing; `wait=True` (`ensure_zone_folder`'s wait and `move_zones_onto`) retries every 2 s with no deadline while ccwuji refuses the widen because its folders lock is held (`ccwuji_folder_retry`). Called by
  `ensure_zone_folder`, by `move_zones_onto` for each zone whose move reports `moved` (at the new base), and by
  `cmd_squash` after a squash or rework returns.
- **`ccwuji_folder_retry(attempt, what) -> object`** (`bin/land_v55/ccwuji_folder_retry.py`) returns `attempt()`'s value,
  calling it again every 2 s, with no deadline, while it raises a `JjError` whose ccwuji answer is outcome `busy` naming `folders.lock`
  (exit 4 also means "ref moved", which is not retried). The first busy refusal prints `<what>: waiting for ccwuji's folders lock: <lines>`
  to stderr; any other exception propagates at once.

### bin/codeteam-land keep-sync: fast-forward a branch_keep branch to origin (v5.5)

- **`codeteam-land <m> keep-sync <branch>`** (`bin/land_v55/cmd_keep_sync.py`, `cmd_keep_sync`) fast-forwards a
  local `branch_keep` branch to origin's copy. On a team whose base is not main (temperare: base develop), main is a
  `branch_keep` branch, the Backporter's release line, moved on origin; this is how the local copy follows it. It
  writes no guard (Wuji's guard holds the refs).
- Refusals, in this order, each exit 5 with the branch unchanged: the team does not have `[land] enabled = true`; a name `git check-ref-format --branch` rejects; the base (manifest `base`, default main); a name not in the
  manifest's top-level `branch_keep`; a ref the guard holds (`guarded_refs`: landing, integration, base); the branch
  checked out in any worktree of the repo (a ref move would leave that worktree's files behind; the message names the
  path); a branch whose local ref is a symbolic ref (checked under the lock before the fetch; the message names the
  target, since an update-ref through it would move the target); no local branch; origin's copy not a descendant of the
  local one (not a fast-forward; the branch is unchanged).
- Under the team's lock (`Lock`), it fetches `+refs/heads/<branch>:refs/remotes/origin/<branch>` from `origin`; a
  failed fetch, including a remote deadline, exits 1 with the branch unchanged. When the two are already equal it prints `<branch> already at <12 hex>` and exits 0 with
  the branch unchanged.
- Otherwise it first runs `cmd_install_hook`, as `install-hook`: it writes the union logs, unsets codeteam's config hook, checks none is left, writes no guard
  and prints `history ccwuji: codeteam-land's config hook is not set; Wuji's guard holds the refs`; a `hook.codeteam-land.` key still set
  stops it with `SystemExit` naming it (exit 1, under the lock, branch unchanged). Then `git update-ref`, under `CODETEAM_LAND_TOOL=1`, moves `refs/heads/<branch>` from the old hash
  to origin's with the old value checked, and it prints `<branch> <old 12> -> <new 12>`.
- It moves no guarded position (integration, base), so `v55-positions.json` is untouched.
- Tests: `tests/unit/land-v55-cmd_keep_sync.py` (unit) and `zone/tests/integration/land-v55-keep-sync.py` (a scratch
  team with a scratch origin: a fast-forward moves; a non-fast-forward, the base and an unlisted branch are refused;
  a symbolic local `branch_keep` ref is refused, with the base, the ref and `v55-positions.json` unchanged).

### Removed v5.4 landing commands

The landing tool uses the v5.5 flow when `[land] enabled = true`; it no longer reads the `v55` key. The v5.4 `land`, `recheck-run`, `land-one`, `land-next`, `land-cancel`, `wo-retire`, `revert`, `wo-tag`, `feature-done`, `backfill-wos`, `promote`, `migrate-v54`, `alpha-bisect`, `migrate`, `doc-fix` and `wo-pull` commands are removed, as are `queue --waiting-on` and `layers --feature`. The v5.4 descriptions below are historical, not current commands.

The landing planner picks a folder's pytest files with `dan.paths.is_test_name`, and nested ones with `is_nested_test` using `TEST_ONE_SKIP_DIRS`. Matching is case-sensitive. It keeps every reached name, nested tests included. When the reached names are every script in the group, it runs the whole group with the plain record key; otherwise it runs only reached names under an `only=` key, and unreached nested tests do not run.

### Historical: bin/codeteam-land wo-pull

- **`codeteam-land MANIFEST wo-pull WO [--landing]`** (`bin/land_v55/core/wo_trees/cmd_wo_pull.py`, `wo_pull.py`)
  merges integration into the work order tree, or with `--landing` the team's landing branch (`[land].landing`,
  default `landing`; in a lab integration again, which is the base unless `[land].integration` names another).
  Exit 0 clean. Exit 2 when the merge fails: `<wo>: merging <branch> conflicts in:` and the conflicted files, the
  tree left mid-merge, or, when git refused to start the merge, git's own words and no conflicted file; either way
  followed by `Resolve it in the work order tree and commit, then queue it again.` Exit 5, nothing merged: an
  unknown work order, a v5.5 request folder (`wo-pull merges into git work order trees only`), or a tree with
  uncommitted changes to tracked files.
- The Stage 4 conflict notice (`bin/land_v55/core/review/landing_conflict.py`, `_conflict_text`) on a non-lab team
  names `wo-pull <wo> --landing`: to merge landing now when the work it conflicts with is landed, or, when that work is
  an earlier entry of the same queue-run batch still in its integration run (`share/codeteam_queue_batch.py`,
  `share/codeteam_batch_causes.py`), to wait until it lands or bounces, and merge landing only if it lands; in a lab
  it still names `wo-pull <wo>`. When the work it conflicts with is X, a member of the work order's own set merged
  before it in this landing and not landed, it says to merge X's branch into this work order's tree and run land again
  with the set. When no conflicting work order is recorded, it says no landed work order that changed these files is
  recorded and asks for a merge of landing now.

### bin/codeteam-land: a queued work order whose branch moved (v5.4 Stage 4, `land`, `finding`)

- `land` queues each member's tip, its branch head at that moment. Stage 4 merges those tips, so a commit made after
  queueing would not land. A member has moved when `refs/heads/<branch>` (its
  record's `branch`) resolves to a commit other than its queued tip; a record with no branch, or a branch git cannot
  resolve, is not moved (`share/lane_branch_head.py`, `share/lane_moved_tips.py`, `share/lane_entry_moved.py`).
- **Cleanup after the merge (`cleanup_landing`, `share/lane_cleanup_landing.py`):** the branch is deleted with
  `git update-ref -d refs/heads/<branch> <tip>`, so only while it still points at the queued tip, then the tree is
  removed. A branch that moved after the guard keeps its branch and tree: `rec["kept_branch"] = {tip, head}` is
  written to `<wo>.landed.json`, the zone gets one NOTE to land the later commits in a new work order, and the landing
  is still recorded at the queued tip (`refs/landed/<wo>`).
- **queue-run (`advance_queue`):** `land-hold <wo> --release` or `wo-hold <wo> --release` (exit 2, `<wo> is not held`, when nothing is held: for
  `land-hold` a queued work order's entry, for `wo-hold` neither the record nor the queue entry; `land-hold` on a work
  order with no queue entry exits 5 with `<wo> is not queued`, except that under [land] v55 the name is taken as a squash's change: see `land-hold` below) releases a held entry, but the
  next pass holds a moved
  entry again, and `land-next <wo>` refuses a held entry (when a member's branch has moved past its queued tip it prints the `land-cancel <wo>, then land
  <wo>` line, else `<wo> is held: release it with wo-hold <wo> --release first`). An entry that `land_entry` holds in the middle of a batch is skipped and the rest of the batch
  lands (`share/codeteam_batch_landed.py`); `land-one` on an entry whose branches moved prints
  `<wo> is held: branches moved past their queued tips: <member> <tip 10> -> <head 10>; land-cancel <wo>, then land
  <wo>` for a held entry, and `<wo> stays queued: ...` with the same tail for one still queued after its batch
  (`share/codeteam_land_one.py`). Hourly, queue-run runs clean_idle, then finish_ended_folders, then
  remove_finished_v54_trees, then sweep_cache_shells, each on its own, so one failing (a stderr line `<name>: <Type>:
  <msg>`) stops neither the others nor the landings.
    - clean_idle also runs `make zone-clean` in each zone folder `zwt/<zone>` idle past `[land] idle_hours` (6) that
      holds build output. It takes the zone's ZIT lock without waiting, so it never cleans while ZITs run, and a held
      lock skips the folder until the next pass.
    - sweep_cache_shells deletes each real directory `wo/<zone>/<name>` that no open work order record's tree names and
      that holds only generated entries (as in folder-remove's gone-workspace route above) or nothing. One an open
      record names is left silently; one holding anything else is kept, printing `kept <path>: no open work order names
      it, and it holds <up to 10 entries>`.
    - finish_ended_folders takes each live v5.5 request folder that is not joined and not
      held, idle past `idle_hours` (git's exact reading). It leaves a folder it cannot read (git
      cannot read it, or git lists more than 5000 changed paths), printing nothing. "Uncommitted changes" in
      finish_ended_folders, and in remove_finished_v54_trees' own check, never counts an untracked root `.test-record*`
      file (the zone tool's test records). A folder with a commit of its own
      past its zone and its record's `merge_parents` and no uncommitted changes is joined; while the zone's ZIT lock is held it is skipped silently
      until the next pass. A join that exits prints `kept WO: join exit N`; exit 3 (rebased onto a moved zone) also
      marks the record "finish_moved", and every later pass then prints `kept WO: rebased onto its zone; its tests run
      again before it joins` and never joins or removes it. Exit 7 leaves it eligible for a later pass to join again.
      A folder with commits of its own and uncommitted changes
      is kept with `kept WO: commits and uncommitted changes`. A folder with no commit of its own and uncommitted
      changes is kept with `kept WO: uncommitted changes in TREE`; its record stays live. A folder with no commit of
      its own and no uncommitted changes is removed, its record retired as "abandoned", printing `removed request
      folder WO (WORKSPACE)`. A removal the library or the file system refuses prints `kept WO: <error>`; one that dies (its
      reason on stderr, as when the folder is still there) prints `kept WO: exit N`; the pass goes on. A record carrying `v55_set` whose zone a landing set holds is kept, printing `kept WO: exit 2`,
      since `zone_set` refuses its set. It sends no
      message.
    - remove_finished_v54_trees removes the tree of a v5.4 record (no "workspace") that is landed or retired: `git
      worktree remove --force --force`, or deletes the folder when git leaves it, then `git worktree prune`, and the
      record gets "tree_removed". A tree that is a symlink, or not under `<root>/wo`, is left, printing nothing. A
      tree git cannot read as its own work tree, or whose `git status` fails, is kept with `kept WO: cannot check for
      changes in TREE`; one with uncommitted changes other than untracked root test records is kept with `kept WO:
      uncommitted changes in TREE`; kept trees get no "tree_removed". A live record that is not queued, idle past
      `idle_hours`, has a commit at or after its cut, and has none of its commits off landing is retired as `wo-retire
      WO --reason carried` (without --force). wo-retire's dirty check
      (`git status --porcelain --untracked-files=normal`) counts an untracked root test record unless git ignores it,
      so such a tree, like any dirty tree, is kept with `kept WO: wo-retire exit N`; a file-system error with
      `kept WO: <error>`.
- **`land-hold`, `queue` and `land/landed.log`:** `land-hold <wo> --because '<reason>'` holds a queue entry, recording
  `"hold": {by, at, because}` (`by` is `CODETEAM_SESSION`, `?` when unset), and, for a queued
  work order, a bare `land-hold <wo>` is refused (exit 2) naming both forms (`say why, or release: land-hold <wo>
  --because '<reason>' | land-hold <wo> --release`); one with no queue entry gets `<wo> is not queued` (exit 5). The two
  flags cannot be given together. Under [land] v55 a name with no queue entry is taken as a squash's change.
  `land-hold <change> --because WHY` holds it out of every batch, recording `{zone, by, at, because}` in
  `land/v55-holds.json` under its change ID: exit 5 (`land-hold <change>: no zone's squash out is at <commit>`) when it
  is no zone's squash out; `<change> is not queued`, exit 5, for a name that names no change;
  `land-hold <change>: <error>`, exit 1, for any other library fault (`JjError`). `land-hold <change> --release` lifts it (exit 2,
  `<change> is not held`; a name that names no change releases the hold recorded under that name itself, and with none
  there is `<change> is not queued`, exit 5). `queue` then prints, after the entries, one line per held squash still
  out (its zone's squash out is still that change), `<change_id>  <zone>  HELD  waits: held by <who> <MM-DD HH:MM>:
  <reason>`; `--waiting-on` lists none. `queue` ends each line with `waits: <state>`, the first that applies:
  `held by <who> <MM-DD HH:MM>: <reason>`; `held, no reason recorded` (a hold of `true`, with no record); `the batch
  now running` (this team's Stage 2 batch; one another team runs under the same work-order name does not count); `<reviewer>'s review, asked <MM-DD HH:MM> (<age>)` for the reviewers still pending (several joined
  with `and`), or `review, no request recorded`; `its turn (reviewed, N ahead)`; `review <value>`.
  `queue --waiting-on NAME` prints only the entries waiting on NAME's review (any case), oldest request first, or
  `nothing waits on NAME`. A queue entry removed without landing appends a `land/landed.log` row
  `{time, wos, result, reason}`, with `result` one of `cancelled` (`reason` is `land-cancel --reason` else `no reason
  given`; plus `by`), `conflict`, `review findings` (plus `findings`, their ids), `set aside` (moved to `queue-stale`),
  or `integration failed` (a batch entry sent back to its zone; `reason` has the commit, the failing steps and, when
  its diff holds any, the frames)
  (`bin/land_v55/core/queue/cmd_land_hold.py`, `bin/land_v55/hold_squash.py`, `release_squash.py`,
  `held_squash_rows.py`, `hold_stamp.py`, `unknown_revision.py`, `squash_holds.py`, `entry_waits.py`, `waiting_rows.py`, `cmd_land_cancel.py`,
  `set_aside_entry.py`; `bin/land_v55/core/review/landing_conflict.py` (`conflict`),
  `bin/land_v55/core/review/send_review_back.py` (`review findings`); `share/codeteam_batch_send_back.py`).
- **`land <wo>` on a queued work order** still exits 5 with `<wo> is already queued`. For each member of its entry
  whose branch moved, it adds `; <member>'s branch moved past the queued tip (<tip 10> -> <head 10>): land-cancel
  <wo>, then land <wo>`.
- **`reviewed <wo>` and `finding <feature> --wo <wo>`** (v5.4) name the state when they refuse (exit 5), from
  `bin/land_v55/core/review/review_refusal.py`: `<wo> landed at <time>: file the finding against the landed work with
  finding <feature> --wo <wo>` (`<time>` is `an unrecorded time` when the record has none); `<wo> was sent back at
  <time> and has not been queued again: nothing to record` (the row's `sent_back`, else its file's modification time);
  `<wo> is a member of the set <wo> + <partners>, which holds its verdict already` (a set member whose review is not
  pending). `finding` gives these lines, joined by `; `, for a `--wo` outside the feature's review, before the `has no
  work orders under review` refusal; a backlog or `--kind security` finding is not checked. `reviewed` on a pass by the
  reviewer already recorded at the row's tip, not sent back and not landed, writes nothing and exits 0 with `<wo>: pass
  by <R> already recorded at <tip 10>; nothing to record`. `finding` takes a set partner from the review rows' `with`,
  not the queue, while the filer owes a pending verdict on one member; a lone work order (no `with`) of the feature that
  the filer passed at its tip counts too; its finding is routed at once unless its review is still pending. `--kind
  security` takes any `--wo` with a review row of the feature or a landed record of the feature, whatever its review
  state. A work order in none of these states keeps its refusal: `reviewed` says `<wo> is not waiting for a Stage 3
  review by <R>`; `finding` says `<wo>: not landed work orders of feature <feature> (...)`, or `feature <feature> has no
  work orders under review (...)` when no work order of the feature is landed, under review, or a lone one the filer
  passed at its tip and that has not landed.
- Tests: `zone/tests/integration/land-moved-tip.py`, `tests/unit/test_lane_branch_head.py`; the other helpers named above are tested by their
  `tests/unit/test_lane_*.py` file.

### zone/zone.mk: clean, zone-clean and tingclean (SPEC v5.5 §28)

- `make zone-clean` runs `zone-tool clean-build` from the worktree root (the current folder outside git). zone.mk
  defines `make clean`, which does the same, only when the root has no Makefile of its own. Neither needs MAKEFILES:
  `make -C <folder> -f <codeteam>/zone/zone.mk zone-clean`. zone.mk stops at parse time, running nothing, when
  `ZONE_ROOT` is empty.
- `zone-tool clean-build` takes no arguments. It looks at any depth below the git root for folders named in shared's
  build output list (`dan.paths.build_output_dirs.BUILD_OUTPUT_DIRS`), including a folder in another letter case that
  the disk opens by one of those names. It does not enter `.git`, a symlinked folder, another checkout (a folder with
  its own `.git`) or a folder it has matched.
- It keeps a whole matched folder that holds a git-tracked file, untracked files in it too, and prints
  `kept <folder>: N tracked files`, with the folder's path from the root. `dan.paths.tracked_output` makes that
  decision from `git ls-files` with `:(icase,literal)` pathspecs, so a tracked `Target/` is kept on a case-insensitive
  disk. zone-tool's git calls drop the inherited `GIT_*_PATHSPECS` variables, so the pathspec magic is always read.
  Shared's `GitAdapter` also removes the inherited literal, glob, noglob and icase pathspec variables from its git
  calls; pathspec magic in operations such as `snapshot_tree` and `changed_paths` is not overridden by that environment.
- It lists every matched folder before removing any. When there is no git root or git cannot list any one of them, it
  prints `clean-build: refused, nothing removed: <reason>` on stderr, removes nothing and exits 1.
- It removes the other matched folders, prints `clean-build: N bytes freed` (the sizes of the files in them) and exits
  0. When a removal fails, it prints `clean-build: <folder>: <error>` on stderr and exits 1; folders already removed
  stay removed.
- `make tingclean` (`zone-tool tingclean`) is manual only: `clean` and it never call each other. It deletes only
  `ccting.db`, `ccting.db-shm`, `ccting.db-wal` and `writer.pid`, as regular files directly in `<root>/.ccting`.
  With none of them there, it reports 0 bytes and exits 0.
- It refuses a symlinked `.ccting`, a live `writer.pid`, and a store not proven Ting's for this root (`.gitignore`,
  `ccting.db` and its tables, any `writer.pid`). It also refuses open files (or when it cannot tell), a main checkout
  with worktrees, uncommitted changes, a queued or running job, and a root Ting does not list.
- It then runs `ccting project remove <root>` and rechecks: no writer or open file came back, `ccting.db` is still
  there and Ting's, and no listed file is new or changed. A refusal here says to register the root with Ting again.
- It deletes only files unchanged since its first snapshot. It never removes search files, foreign files or
  subfolders, and never runs `ccting uninit`.
- It prints `tingclean: N bytes reclaimed from <root>/.ccting` and exits 0. A refusal or failure prints
  `tingclean: <reason>` on stderr and exits 1.

### bin/zone-tool ledger: the ledger files are git-excluded

The ledger lives in `CODETEAM_LEDGER_ROOT` when it is set, whatever the current folder: a lane session's launch
script sets it to the folder codeteam's patrol, sweep and push-up read (`lane_ledger_dir`: the lane folder for a lane
without a `ref` on a team that lands with codeteam-land, else the lane's standing worktree), and `zone-tool backlog`
then names the zone after that folder. Unset, it lives at git top inside a checkout, else in the current folder.
Outside a checkout, nothing is excluded and there is no exclude warning.

In a checkout, every `zone-tool ledger` write (add, stage, close, first) adds missing `/.ledger.md` and
`/.ledger-closed` lines to the shared `info/exclude` (`git rev-parse --git-path info/exclude`), which every
worktree reads. It never rewrites other lines. An update failure warns but does not fail the ledger write. The
entries keep untracked ledger files out of `git add -A`, so push-up does not refuse them. A file already tracked
stays tracked. `zone-tool`'s test-record hash skips both files while they are untracked; a tracked one's changes count. It also skips untracked `.test-record*` files, and for a `.test-record*` file HEAD holds it uses HEAD's content (one HEAD does not hold is left out), so writing a record never changes the hash.

### bin/zone-tool test: test records

`zone-tool test` writes `.test-record.json`, or `.test-record-<key hash>.json` for a keyed run (not on a ccjin team:
see `bin/zone-tool on a ccjin team`).
`ZONE_KEY_DIRS` (a keyed run's key folders): colon-separated entries, each relative to the worktree top, absolute, or led by `~` (under HOME); the hash keys on the entry as written.
These fields belong to the test record, not the queue job:

| field | meaning |
|---|---|
| `commit` str or null | Full git HEAD commit SHA at the start of the run (the commit landing's Stage 2 reads); null when there is no HEAD |
| `clean` bool | At the start of the run, HEAD exists, no tracked path has staged or unstaged changes against HEAD (a tracked path whose name starts `.test-record`, at any depth, does not count), and there are no untracked non-ignored files except bookkeeping names `.test-record.json`, `.ledger.md`, `.ledger-closed`, `.comment-review`, names starting `.test-record`, and paths under `.codegraph/`. In a sparse request folder, the check covers only the git paths its sparse paths cover, read by the Git port’s `sparse_paths` with `git sparse-checkout list`: paths no sparse path covers and untracked paths under `cargo-target/` at the root do not count; when the sparse paths cannot be read (a refused `[land] history` or a git failure), the plain git check stands. `ZONE_HASH_IGNORE` does not exempt tracked changes or untracked files from this check |
| `group` str | `test_group()`: `CODETEAM_TEST_GROUP`, else `GROUP`, stripped; unset or empty in both means `unit` |
| `result` str | `PASS` (exit 0), `NO TESTS` (exit 0 and the whole output says no test ran, each line judged with its terminal colour codes stripped; a no-tests signal is test-one's `no tests`, pytest's `no tests ran`, vitest's `No test files found`, cargo's `0 passed; 0 failed`, a pytest stats line counting skipped tests or a vitest `Test Files` or `Tests` summary counting only skipped and todo; a line showing a test ran is a count above 0 of passed, failed, xfailed or xpassed, `Executed N tests` or Swift Testing's `Test run with N tests`, each with N of 1 or more, or a test-one summary, never a vitest `Test Files` summary. A run with a signal and no such line is NO TESTS, through test-one or not, unless it is the cargo filtered-out FAIL below, while some passed and some skipped is a run; errors are not a ran word; also, exit 0 without running the command, a run whose `--scope DIR` holds only placeholder files (`placeholder_only`, below)), `FAIL` (nonzero exit without a fault phrase (`BROKEN` below), recorded with that exit; or a nonzero run whose test-one output holds ran-no-test legs (`FAIL <files> (exit <n>, ran no test, <s> s)`) and no other failed leg, recorded with exit 1, reason `ran no test: <files>`, and `zone-test: FAIL: ran no test: <files>` printed; or a fresh exit-0 run, recorded with exit 1 and `zone-test: FAIL: <reason>` printed, of group `integration` or `validation` whose `--scope DIR`'s package has a `Package.swift` (the worktree's own `Package.swift` when DIR is at or under the root and no package lies between) declaring a `.testTarget` with `path:` under `Tests/Integration/` (`Tests/Validation/`) and whose whole log, colour codes stripped, shows no test ran by the rule of a line showing a test ran above; or a fresh exit-0 run that `group_ran_none` does not already fail, recorded with exit 1, reason `cargo ran no test: <N> filtered out` (see `reason` below) and `zone-test: FAIL: <reason>` printed, whose whole log, colour codes stripped, shows no test ran and which is, in a unit run, one whose cargo `test result:` lines that read `0 passed; 0 failed` filter out N tests in all, N of 1 or more; in an integration or validation run whose log holds a cargo `test result:` line, a FAIL whatever N when the run's folder (the `--scope DIR`'s package, else the worktree root) holds a `.rs` file that is a test file by path (`is_test_file` with the team's `[land] test_globs`) under a folder of that group; unless `CODETEAM_RIT_SELECTOR` is set to a non-blank value (a RIT step's selector filtered it on purpose: then `NO TESTS` as above)), `HUNG` (the hang rule stopped the tree, exit 124), or `BROKEN` (nonzero exit and output containing, case-insensitively, a fault phrase: out of space (`no space left on device`, `database or disk is full` or `out of space`), package resolution (`could not resolve package dependencies`) or build database in use (`two concurrent builds running in the same filesystem location`), unless HUNG). Only `PASS` and `FAIL` can answer `--cached` or `--single`, and a `FAIL` of a `one <DIR>` key answers neither a filtered run, nor a `DIR` that is not a folder, nor a whole run that the whole-run guard lets through (a FAIL whose failure lines (test-one's `FAIL`, pytest's `FAILED` and `ERROR`, read from the run's whole log and its last lines) and `failing_files` name no existing path under DIR; with no failure line, its last lines and `failing_files`; a later pass in the same groups of any filtered run of DIR (`PYTEST_ARGS=-x` among them) or of a narrower DIR the failure named, a later whole pass of a wider DIR, or every test file the failure named deleted), since that rerun must run; `test-status` treats every current result but `PASS` and `NO TESTS`, including records with `TIMEOUT`, as a failure |
| `failing_files` list of str | `FAIL`: each test file vitest's failure lines name anywhere in the whole log (colour codes stripped, a project label skipped), once, in order of first appearance; `[]` for every other result or a log with no such line |
| `skipped` int | The sum of `N skipped` counts on pytest stats lines and skipped counts on vitest `Tests` summary lines throughout the run's whole log, with terminal colour codes stripped; zero when none match. Vitest `Test Files` lines and cargo ignored tests are not counted |
| `file_seconds` object | Each test file's seconds: repo-relative path to seconds (2 places), largest first. A pytest file's is the sum of its tests' setup, call and teardown durations across every leg of the run, read from the durations lines of the `--durations=0 --durations-min=0` every test-one pytest command carries (`DURATIONS` in `lib/dan/zone/cmd_test_one.py`; the command's layout is under zone.mk's kinds-by-name lines, below), its path resolved against the leg's rootdir (the last `--rootdir` word); a script or `.sh` leg's is the wall seconds on its `ok` or `FAIL` line; `{}` when the run printed none (a command other than test-one, say). The durations lines and pytest's `slowest durations` header go to the record's `.log` only, not to the run's printed output or the record's `tail`, so the tail keeps a failure's excerpt |
| `load_at_start`, `load_at_end`, `load_mean` numbers or null | The machine's 1-minute load average (`os.getloadavg()[0]`) at the run's start, at its end (read when the record is written), and the plain mean of the start sample, one sample at each hang-watch poll and the end sample; each to 1 place. All three are null where `os.getloadavg` does not exist (Windows) or any sample of the run is missing: no reading is recorded, never `0.0`. They feed only the record, never a decision |
| `reason` str or null | `HUNG`: a `hung:` reason naming silent seconds, CPU seconds and the threshold; `BROKEN`: `<fault label>: <first matching output line>` (label `out of space`, `package resolution` or `build database in use`), stripped, cut to at most 200 characters around the matched phrase; for that FAIL, the sentence naming the `Package.swift` and the group's folder; for a ran-no-test FAIL, `ran no test: <files>` (the no-run legs' files, space-joined); for a cargo filtered-out FAIL, `cargo ran no test: <N> filtered out` (N summed over the run's zero cargo test-result lines), with `; <folder> has <group> tests (<file>)` appended in an integration or validation run (`<folder>` relative to the worktree root, `.` for it; `<file>` the first matching file in path order); null for other results. This is distinct from the queue job's `reason` |

A record whose `skipped` count is above zero never answers `--cached` or `--single`, whether it passed or failed, and is not restamped to a new scope. Its PASS does not count as a later pass that unlocks a whole run. A record without `skipped` takes its count from pytest stats lines and vitest `Tests` summary lines in its recorded `tail`; a skip outside that tail is not detected. For `covered`, a passing record (PASS or NO TESTS) with skips is treated as absent. When no record covers and such records exist on this exact code, the not-covered line adds ` (N record(s) on this exact code skipped tests and prove nothing)`.

For the cargo filtered-out FAIL, a `.rs` file under `target` or a folder in `TEST_ONE_SKIP_DIRS` does not count. `dan.paths.skip_dirs.TEST_ONE_SKIP_DIRS` is a frozenset naming folders the nested test walk does not enter: `__pycache__`, `node_modules`, `cargo-target`, `.build`, `build`, `dist`, and `venv`; dot folders are skipped too. Test-one's Python and kind-region walks, the cargo group walk, and landing's repository test list use this set.

The clearing lines a locked whole-run FAIL prints name each existing failing path under DIR in sorted order. A folder
of another kind gets no line with kinds by name on or off; a file of another kind gets its own line only with kinds
by name off. When any such path is named, a `make zone-test-one DIR=<DIR> PYTEST_ARGS=-x` line follows the others.

`dan.zone.commit_state` reads tracked status and untracked paths through the Git port. For a sparse checkout,
`dan.paths.sparse.git_noise` filters each list using literal sparse entries. Only untracked files under the
root `cargo-target/` receive the build-output exemption.

`--scope DIR` names the folder the run tests: the record stands until something DIR's tests can touch changes. When
`placeholder_only` (`lib/dan/zone/placeholder_only.py`) accepts DIR, the run does not start the command: it prints
`test-one: <DIR>: no tests` to stdout and the log, and records `NO TESTS`, exit 0, with every field a run records and
the given command. It accepts DIR when DIR is a folder inside the worktree and not the root, no package
(`Package.swift` or `Cargo.toml` below the root, `package_of`, or the root's own `Package.swift`, which the group gate
counts; a root `Cargo.toml` workspace does not count) lies at or above it, every file under it on disk (ignored and
untracked files included) is a placeholder (`.gitkeep`, `.keep`, `.DS_Store`), and no manifest (`Cargo.toml`,
`Package.swift`, `pyproject.toml`, `setup.py`, `package.json`) lies at any depth; a folder with no files counts. A
placeholder folder inside a package runs as usual, under that package's group gate.

`is_cargo_package_table(manifest: dict | None) -> bool` performs no file access and returns true exactly when the parsed manifest's `package` entry is a dictionary; workspace-only, non-table, empty and `None` inputs return false. `is_cargo_package(folder, *, ports)` applies that predicate to the parsed `Cargo.toml`; a missing or malformed manifest and a workspace-only manifest are not Cargo packages. A nested Cargo leg reads the manifest once and reuses the parsed table for package validation and target selection. `package_of(root, d, *, ports, tracked, manifests, at_root)` finds the nearest package at or above `d` with a selected manifest. `manifests` defaults to `("Package.swift", "Cargo.toml")`; `at_root` defaults to false and excludes the worktree root itself. The required `tracked` argument supplies the `TrackedFiles` interface, `files(repo, *, paths=())`, for tracked-file lookup; the zone and landing git indexes both satisfy it.

A direct child of a Swift or Cargo package, including one at the worktree root, whose `pyproject.toml` is git-tracked is its own package for `package_of`: a test of DIR inside it is scoped to the child and does not inherit the parent's Swift test targets. A folder with only a `pyproject.toml` and no such parent, or an untracked child, keeps the earlier package answer. This child also counts as a package in the placeholder and group checks above.

A request folder's run outside the unit group of a folder or the lane's whole set is refused before any record answers and before the command runs: REFUSED on stderr, exit 5, no lock, no record. This applies when the folder's real path holds a `wo` folder, `CODETEAM_LANDING` is not 1, the group is not unit, and the target (`--scope DIR`, else the lane's zone) names the folder's root or any existing folder, a `~` form included; a file target is allowed (`lib/dan/zone/whole_set_refused.py`).

`--timeout N` and `--timeout=N` are accepted and ignored, with no effect since v5.2. There is no absolute runtime
limit. The hang rule requires both no output line for at least the whole window and CPU used by the root and
its descendants below the CPU threshold over that trailing window. HUNG takes precedence over an out-of-space
signature. The tree receives TERM, then KILL if the root has not exited within 15 seconds. Stderr says
`zone-test: HUNG: <reason>; stopped the run and every process under it`.

The shared settings are `CODETEAM_HANG_WINDOW` (seconds, default `600`) and `CODETEAM_HANG_CPU_PCT` (percent of one CPU,
default `1`). A missing, non-numeric, non-finite or non-positive value uses that setting's default. Both settings
reach zone-tool under the runner through the submitted job's `env`.

While `--single` waits for another run's lock, it prints
`zone-test: a run is already going in this worktree; waiting for its result` at once, with repeats scheduled every
`CODETEAM_HANG_WINDOW / 4` seconds using the job's environment settings. Waiting for the lock is not testing;
these lines provide output for the runner's hang backstop while the caller waits.

CPU samples include each live process's own and reaped-children CPU, so workers that start and exit between samples
still count. A failed process listing, missing root or failed per-pid CPU read makes the sample unknown; an unknown
sample in the trailing window prevents a hang decision, so a tree whose descendants keep exiting may be judged only
once a whole window of known samples passes. No sample in the trailing window also prevents a hang decision: no evidence is not evidence of idleness. Output lines and CPU at or above the threshold prevent a hang decision;
quieter or lower-CPU work can be judged hung. A descendant reparented out of the tree by a double fork to launchd
takes its CPU with it, so that work is not observed.

### bin/zone-tool commit-record: clean unit proof for a commit

Usage: `zone-tool commit-record <commit> [--key K]`.

On a ccjin team no line is written and the commit's ccjin receipts answer (`bin/zone-tool on a ccjin team`). Elsewhere
every finished `test` run with a commit appends one JSON line to
`<git_dir(root)>/zone-test-commits.jsonl`, in this worktree's own git directory, not in the working tree or the
common git directory of linked worktrees. Each line has `commit`, `clean`, `group`, `key`, `result`, `exit`, `time`
`record` (the record's file name), and `skipped` (the run's skipped-test count). Results include PASS, NO TESTS, FAIL, HUNG and BROKEN.

A matching cached or single-run record also appends a line with `answered: true` when the tree is clean now and the
record's group (missing means `unit`) equals the current group. This applies both to `test` and to `job submit`'s
record-hit path. The line names the current commit and answer time, but carries the answering record's result and
exit; the original run's commit, cleanliness and group fields in the record are not rewritten. The snapshot used
for the existing cache lookup is reused. Cached answers, scope hits, `test-status` and `covered` keep their existing
outputs and exits.

The lookup resolves `<commit>` with `git rev-parse --verify <commit>^{commit}` and keeps log lines at that full SHA
with `clean: true` and `group: "unit"`. With `--key K`, only that key counts; K is normalized as for `test --key`
(`" ".join(K.split())`). A passing line (PASS or NO TESTS) with `skipped` above zero is ineligible and is passed over before picking the newest line per key; a line without `skipped` counts as zero. Thus an older clean line can still answer, including an older failure. File order decides the newest eligible line per key, not timestamps.

- Exit 0 when every key's newest line is PASS or NO TESTS; print the newest of them.
- Exit 1 when any key's newest line is neither PASS nor NO TESTS; print the newest such line.
- Both use one line: `<result> <time> commit=<sha> key=<key or "zone suite"> record=<file>`.
- Exit 2 when no eligible line exists, or the commit does not resolve; print
  `none: no clean unit-group record at <sha or the given text>`.
- Bad usage exits 2 with `usage: zone-tool commit-record <commit> [--key K]` on stderr.

Without `--key`, any key counts, including a filtered run. For proof of the zone's unit run, land must pass that
run's key: zone-test-one's normalized `one <DIR> ...` key, or the zone suite's empty key (`--key ""`). A passing
filtered run alone is not proof of the whole zone's unit run.

### bin/zone-tool grant: one more whole run in a request worktree

Usage: `zone-tool grant <worktree> <DIR> [group=G] [test-group=G] [cmd=H] [env:NAME=V] --reason TEXT`, or the full-key form
`zone-tool grant <worktree> one <DIR> ... --reason TEXT` (its words start with `one`), stored as given; words starting
`review` (`zone-tool grant <worktree> review <unit> --reason TEXT`) are stored as given too.

The short form names one counted whole-run key: a key the worktree's guard file counts under `whole`. A key's short
form is its words after `one` without its `owns=` word (`cmd=` stays, so a bare-DIR grant does not match a non-default command's key). The words match as a set, in any order, and DIR matches with
or without a leading `./`. The one match gets one more whole run, stored under its full key, and a `log` row
`{time, key, reason, by}` (`by` is `CODETEAM_SESSION`). No match exits 2 with the guard file unchanged and prints
`counted whole-run keys:` and each counted key's short form. Several (keys differing only in `owns=` or in DIR's
spelling) exit 2 the same way and print `name one by its full key:` and each matching full key. A damaged guard file raises, naming
its path, before any matching.

The budget: in a worktree whose path contains `/wo/` or `/requests/`, each key gets `ZONE_WHOLE_BUDGET` (default 4)
whole runs plus its grants. Past it, `zone-tool job submit` exits 5 with
`zone-test: REFUSED: this request worktree has used its <budget> whole runs of <DIR>.`, ending with the line
`zone-tool grant <worktree> <short form> --reason <why>` (unquoted). On a ccjin team the count rises as
`bin/zone-tool on a ccjin team` says.

### bin/zone-tool on a ccjin team (SPEC-tatertot-stage5 5.1)

A ccjin team is selected by its manifest (`CODETEAM_MANIFEST`, a leading `~` read as HOME): an integer `[land] jin` selects it only when `2`; otherwise, when `jin` is not an integer, a list or tuple `[land] root_files` containing `jin.toml` selects it. A `jin.toml` on disk alone does not make one. Land uses the same selection. With no manifest or no selection, zone-tool works as the sections above say; so it does when a manifest is named but cannot be read or parsed, and then it
prints one stderr line per process, `zone-tool: CODETEAM_MANIFEST <path> cannot be read or parsed: <error>`.

**`test` and `test-one`** (and so `make zone-test-one` and `make zone-test`, whose queued job runs `test`). In `test` a request folder's non-unit-group run of
a folder or the lane's whole set is refused first (`whole_set_refused`, exit 5, as `zone-tool test` above says). After that no record answers, the given command does not run, and no `.test-record*`
file and no `zone-test-commits.jsonl` line is written. zone-tool runs `ccjin` on DIR (`--scope DIR`, else the lane's
zone `CODETEAM_ZONE`, else `.`) at the run's level: group `unit` is ccjin level `unit` and `validation` is `validation`;
`integration` is level `zone` when DIR selects a zone check, else level `integration`, never both. The binary is `ZONE_CCJIN`, else `ccjin` on PATH. A binary that cannot start prints `ccjin could not start: <error>` on stderr and is read as ccjin's `broken` answer (exit 2): `test` and `test-one` then give rc 2, and `covered` and `commit-record` give their own failing exit after that line. The steps:
1. `ccjin status --level <level> <DIR>`. A problem in a check file, an error answer or a status with no checks list prints why and
   exits 2. No check selected at the level prints `test-one: <DIR>: no <level> checks` and exits 8.
2. Type check first: the level-`unit` `command` checks under DIR (on an owns lane, among the lane's unit ids; none when it lists no unit checks) run in one `ccjin run <ids>`. A type check exiting 1 stops the rest
   (exit 1); any other nonzero exit stops it with exit 2.
3. Failing tests first: a check whose last receipt failed and whose runner is `pytest` runs `ccjin run <id> --failed`.
   Still failing, its whole run is skipped (exit 1); passing, it runs whole. A failed `command` check runs whole again.
4. The rest run in one `ccjin run <ids>`.

On an owns lane (its manifest `[[lanes]]` entry has `jin_checks`; the lane is the entry whose owns, joined with ':',
equal `CODETEAM_OWNS`, else the one named `CODETEAM_SESSION`; an entry with `jin_checks` needs a `name` key, since the reader finds the lane by its owns, else by its name, and takes the lane's name from that key; a nameless entry, a `jin_checks` table and no `name`, prints one stderr line, `ccjin: lane with owns <owns> has jin_checks but no name`, and for its zone or the repo root refuses with exit 2 and no ccjin call: `test`, `test-one`, `covered`, `commit-record`, `test-status` with no args, and `job submit`'s proven reading, which leaves the job to `test`; any other DIR keeps the folder form; a session with no lane entry at all acts as for no lane, bar the orc zone below) whose DIR is the lane's zone (its `path`, default `.`,
which is also the default scope) or the repo root (`.`, `./`, the root's absolute path, or a `~` form of it, a leading `~` read as HOME), ccjin is given the ids `jin_checks` lists for the run's level (for group `integration`, its `jin_checks.zone` ids, else its `jin_checks.integration` ids), in full and in listed
order, in place of `--level <level> <DIR>` and `<DIR>`. Any other DIR is read by what it is:
- A DIR that is an existing file runs alone as one `ccjin run -- <command>`: a `test_*.py` or `*_test.py` file through pytest, another `.py` file by the interpreter (`ZONE_PYTHON`, else `/opt/homebrew/bin/python3`), a `.sh` file by bash; no status call and no type check, so no check whose covers reach the file runs whole. Exit 0 is 0, 1 is 1, any other 2; any other kind of file prints `test-one: <DIR>: a by-file run takes a .py or .sh file` and exits 2 with no ccjin call.
- A folder zone's DIR (the repo root, or the `path` of a manifest lane, on a lane without `jin_checks` or with no lane; a session whose lane has no manifest entry (orc with no `orchestrator_jin_checks` too) acts as for no lane, so its own zone is a folder zone only where some lane lists it as a `path`) is named by the ids of its own checks at the level: those declared in the `jin.toml` files at or under it, less those under a lane's path nested inside it (its own `jin.toml` first, then the others in sorted path order). For group `integration` they are its level-`zone` checks, else its level-`integration` checks. With none, it prints `test-one: <DIR>: no <level> checks` and exits 8, with no ccjin call.
- An existing folder that is no zone (on an owns lane, any folder but its zone and the repo root) runs as one command check (below).
- Only a missing DIR keeps the folder form, `--level <level> <DIR>`, and exits 8 when it selects no check at its level.

A lane that lists no ids for the level prints
`ccjin: lane <name> lists no <level> checks (jin_checks.<level>)`, exits 8 and makes no ccjin call; a nameless lane still exits 2.
The orchestrator session (CODETEAM_SESSION `orc`), when the manifest has a top-level `orchestrator_jin_checks` table, is
the zone orc (SPEC-tatertot-stage5 §1 "An owns zone's check lists"): path `.`, owns `orchestrator_owns`, matched only
after the owns and name matches, so a queued step carrying a lane's CODETEAM_OWNS still gets that lane. Its check lists
are that table's levels. A level with no ids prints `ccjin: the orc zone lists no <level> checks
(orchestrator_jin_checks.<level>)` and refuses as a lane does. Without the table, orc acts as a session with no lane
entry.
The manifest's `[[lanes]]` key `jin_checks` is a table of level to check ids; team.json carries it only when the
manifest has it. On a ccjin team, any lane's `jin_checks.unit` must be a non-empty list of id strings, and an owns lane
(`owns`, or `path = "."`) that is not pinned (no `ref`) must carry it; the render refuses a lane that breaks either
rule. An entry carrying `jin_checks` with no `name` makes `sync_lanes`, and through it the render and
`codeteam sync-lanes`, refuse before anything is written.

In a Wuji request folder (a `.git` file naming a git dir that holds a `wuji-folder.json` of kind "request"), a `ccjin run <ids>` from `test` or `test-one` first adds the files the named checks cover that the folder lacks: the covers come from `ccjin checks --json`, are expanded to files at `@` and never widened as a folder, and the work runs under a lock in that git dir, with the added paths in `codeteam-ccjin-widen.json` there. After the run, also on failure, interrupt or SIGTERM, it removes exactly those paths. Covers are matched in Python against file_list at @ (ccjin_cover_files), by jin's cover rule: `*` and `?` stop at `/`, a matched path takes in everything under it, and `[`, `]`, `{` and `}` are literal. A ccjin run's one-run widen calls codeteam_jj.widen_for_run (it records no need and returns only the paths gained, () when none) and narrows afterwards with codeteam_jj.narrow_folder(folder), which takes no paths and sets the checkout back to the request's own paths. A `ccjin run` that answers `not checked out` with `paths` (paths beyond the named checks' covers, such as a top-level file of a `covers = "package"` check, which `ccjin checks --json` lists with no covers when no receipt answers) has the listed paths and folders widened the same way, together: their files at `@`, or the listed paths themselves when those give no file, are added and recorded in the same file, and the run is repeated; an older ccjin build sends one `path`, read as `[path]`. This repeats while a refusal adds a path; the first refusal that adds none is the answer. A narrow that fails prints one line and keeps the file, and the next run narrows the leftovers first. An error answer to `ccjin checks --json`, or one with no `checks` list, is the run's answer: nothing is widened and no run starts. A `JjError` from expanding the covers or from a widen answers `{"verb": "run", "error": "broken", "reason": "request folder not widened for the run: <error>", "exit": 2, "next": ""}` with no further run; the narrow still runs. A `ccjin run -- <command>` (a file, a command check) adds nothing.

Each call prints `ccjin run <words>`, then one line per check. The exit is 0 only when every selected check is proven; 1 when any check failed, a mixed run included; 8 when the run selects no check at its level; 2 for every other end (no tests, a check neither proven nor failed, a ccjin error, a status with problems, an error in zone-tool itself). The runner settles 8 and 2 broken; land records 8 as skipped. `zone-tool test` with a non-blank `PYTEST_ARGS`, `SWIFT_TEST_ARGS` or `CARGO_TEST_ARGS`, or with a `--scope` that is an existing folder and no zone, runs the given command as one command check, `ccjin run -- env CODETEAM_CCJIN_INNER=1 PYTHONDONTWRITEBYTECODE=1 [NAME=value ...] <command>`, where each of `PYTEST_ARGS`, `SWIFT_TEST_ARGS` and `CARGO_TEST_ARGS` that is non-blank rides in the prefix as `NAME=value`, its value stripped, in that order, so a narrowed run's receipt is kept apart from the full run's; exit 0 is 0, 1 is 1, any other 2. `zone-tool test-one <DIR>` of an existing folder that is no zone runs the same way, with the command `<ZONE_PYTHON, else /opt/homebrew/bin/python3> <this tree's bin/zone-tool> test-one <DIR>`. A `test-one` with `CODETEAM_CCJIN_INNER=1` takes the planned run (the one the sections above describe, which honours `PYTEST_ARGS`) and does not start ccjin again.

**The budget.** `zone-tool job submit` still refuses past `ZONE_WHOLE_BUDGET` plus grants (exit 5, the same text). The
count of `whole[key]` rises only after a `zone-tool test` on a folder DIR, whatever its filter words, whose whole call (step 4) ran a check (`"answered": false`). The type-check call and the `--failed` calls
never count, so one test counts at most one whole run. A run answered wholly from receipts costs nothing. Submit answers
with no job and no guard when `ccjin status` says every selected check is proven. That status runs to its end. When it does not prove every selected check, the job is queued, and the runner runs it, or job submit's fallback does when no runner is live. On an owns lane the selected checks are its ids for the level.
A status selecting no check is not proven, nor is a nameless lane's zone or the repo root, nor a folder zone with no own checks at the level, nor a scope that is an existing file or a folder that is no zone (neither asks ccjin), so the job goes on and `zone-tool test` exits 8 (2 for a nameless lane; for a file or a folder that is no zone, the exit of its one ccjin run). The type-check guard
(`ZONE_CHECK_CMD` / `make check`) and the whole-rerun lock do not apply: step 2's level-`unit` `command` checks and
step 3's `--failed` run take their place.

**Reading the proof.**
- `zone-tool test-status` passes `ccjin status <args>` through: its exits 0 and 1 are kept, any other exit is 2; a ccjin that cannot start exits 2 with one line, `ccjin could not start: <error>`. With no args on a lane
  listing `jin_checks`, or the orc zone listing `orchestrator_jin_checks`, the args are every id it lists: unit, zone, integration, then validation, each once. A lane listing no id
  exits 2 with the line `ccjin: lane <name> lists no checks (jin_checks)` (the orc zone: `ccjin: the orc
  zone lists no checks (orchestrator_jin_checks)`) and makes no ccjin call. On a nameless lane with no args it exits 2 with no ccjin call, the stderr line its one line; a session with no lane entry and no orc table runs a bare `ccjin status`.
- `zone-tool covered` reads `ccjin status --level unit <zone>` (on an owns lane, the lane's unit ids in its place; a lane listing no unit
  checks prints one line and exits 2; a folder zone with no own unit checks prints `not covered: no unit check is proven on this exact code` and exits 1; a nameless lane with its zone or the repo root as DIR exits 2 after the stderr line): exit 0 when at least one check is proven and none is
  failed, hung, broken, disputed or not available, else 1. Push-up's record door reads it unchanged.
- `zone-tool commit-record <commit>` reads `ccjin proven <commit>`'s level-`unit` checks: any failed exits 1; at least
  one proven and none failed exits 0; none proven exits 2 with `none: no clean unit-group record at <sha>`. `--key`
  cannot narrow under ccjin; it is ignored, with one printed line.
  On a lane listing `jin_checks` (the orc zone, `orchestrator_jin_checks`), only the checks whose id is in
  its unit list count; a lane listing none exits 2 with `ccjin: lane <name> lists no unit checks (jin_checks.unit)`
  (the orc zone: `ccjin: the orc zone lists no unit checks (orchestrator_jin_checks.unit)`). On a nameless lane it exits 2 with no ccjin call, the stderr line its one line.

**Counting runs.** Each `ccjin run --json` that made or answered a check and did not exit 2 carries `saved.runs_made` and
`saved.runs_answered` (SPEC-tatertot-stage5 4, 5.1 "Done when"). ccjin also appends one line to `~/.local/state/ccjin/savings.jsonl` for each `ccjin run` call that
made a run or was answered from a receipt and did not exit 2; each line holds `time`, `folder`, `verb`,
`output_tokens` and `baseline_tokens`.

**zone-tool's run log.** Each `ccjin run` zone-tool makes on a ccjin team (`zone-tool test` and `test-one`, through `ccjin_test` or `ccjin_command_run`) appends one JSON line to `<CODETEAM_LEDGER_ROOT>/ledger/reports/ccjin-runs.jsonl`, beside the coordinator's other reports. Each line holds `time` (ISO 8601 UTC, seconds), `zone`, `words`, `exit`, and `runs_made` and `runs_answered` copied from the answer's `saved` object when ccjin gave them (absent stays absent). When `exit` is not 0 the row also holds the answer's `error`, `paths` (or `path`, from an older ccjin build) and `reason`, each where the answer has it, and, when ccjin wrote to its stderr, `stderr`: the last 20 of those lines, newlines stripped, in order. It is written only when `CODETEAM_LEDGER_ROOT` is set. Unset or blank, or when the write fails, zone-tool prints one stderr line and writes no row; the rc does not change. Each ccjin call zone-tool makes through this log (`status`, `checks`, `show` and `run`) passes ccjin's stderr on once ccjin has answered, not as it is written. `status`, `show`, `proven` and `covered` calls are not logged, and neither are codeteam-land's own `ccjin run` calls (G4/G7/G9, in the "ccjin teams at G4 and the landing" bullet under the land section).

### bin/zone-tool review_findings: review findings in a request folder's guard file (SPEC-tatertot-stage4 §4.2)

The guard file `<git_dir(folder)>/codeteam-test-guards.json` (`_guards_load_strict`/`_guards_save`) holds a
`reviews` list. Each row is `{unit, review, verdict, security, findings, time}`; `security` is true when the row
has findings and every one is kind `"security"`. Each finding has `where` (file:line), `reason`, `kind`
(`"security"`, another kind, or null), `text`, `severity` (the reviewer's digit, normally 1, 2 or 3, or null), `owner` (the `zone` the
caller passes) and `wo` (the work order). The hooks lane's review hook (share/claude-hooks/review-record.py, tested by
tests/runtime/integration/test_zone_guard_review_record.py; it lands with the hooks lane's change) is a PostToolUse hook
on Agent/Task calls whose `subagent_type` is `change-reviewer` or `spec-guard-check`. It passes the unit from the
brief's `Unit:` line; the review type `join` or `resume` from a `Review:` line, else `counted`; the verdict `PASS`
(change-reviewer PASS or PASS WITH FINDINGS, spec-guard-check CLEAR) or `FAIL` (FAIL, FINDINGS); every finding parsed
from the return on a FAIL, and only its `"security"`-kind findings otherwise; zone = `$CODETEAM_SESSION` (or `"?"`); and
wo = the worktree folder's name. When record_review raises, the hook tells the lead the review was not recorded and
never fails the tool call. record_review stores the unit, the review type (`review`), the verdict and the findings
(rebuilt with `owner` and `wo`); it checks none of them.

The writer is `record_review(folder, review, *, zone, wo, ports) -> dict` in `dan.zone.record_review`, for the hooks lane's review hook to call. `review` is
`{unit, review, verdict, findings}`, each finding `{where, reason, kind, text, severity}`. It collapses the unit's
whitespace, adds `owner` = zone and `wo` = wo to each finding, sets `security` and `time`, appends the row (re-read,
append, then atomic replace through a temp name unique to the write, all under the guard file's lock
`<git_dir>/codeteam-test-guards.json.lock`) and returns it. A guard file that cannot be read or parsed raises rather
than being replaced. zone-tool's other guard-file writers (the test guards, `zone-tool check`, `zone-tool grant`)
take the `reviews` rows on disk when they save, under the same lock, so a review recorded meanwhile is kept; they
too raise on a guard file that cannot be read or parsed rather than replacing it. A `zone-tool job submit` that would
queue a run refuses a damaged or unreadable guard file with REFUSED (5), naming the file; the file is left unchanged and
no check runs. A submit answered from a record, joined to an identical queued job, run inside a running job, or landing
does not read the file.

The read is `review_findings(folder, *, ports) -> list[dict]` in `dan.zone.review_findings`. Land binds the ports in `dan.program.zone.land_zone`. The result includes every finding of every
recorded review, in record order, each `{"where", "severity", "owner", "text", "wo", "kind", "reason"}`. A folder
that is gone, or where git's English message says it is not a git repository (any other git failure, or a localized
git, raises), returns `[]`, as does one with no guard file or whose guard file has no `reviews`; a row with no
`findings` has none. A folder inside a worktree reads that worktree's guard file. Anything else that could hide a
finding raises rather than reading as none: git missing from PATH, a guard file that cannot be read or is not valid
UTF-8 or JSON, and a damaged one whose `reviews` is not a list, or holds a row that is not an object, a row whose
`findings` is not a list, or a finding that is not an object (ValueError naming the guard file). Land's removal hold is
to call it on a request folder or work order tree before any command removes it (through `security_findings`, from `remove_request_tree`, which removes a v5.5 request folder for the join, `folder-remove` and the cleanup of a folder whose lead ended without joining (a folder still there after the removal, or made again since, that is a real directory inside `wo/` holding only generated entries is deleted by it; any other leftover is kept and the call dies); `cmd_wo_retire`, which closes a v5.4 work order's tree; and `remove_finished_v54_trees`, which removes finished v5.4 trees; SPEC-tatertot-stage4 §4.2) and keep the findings with `kind == "security"`.

### The build queue: job files, the runner's state, and `zone-tool job` (settled S-16)

Every test run and every gated build (`swift`, `cargo`, `xcodebuild` through `bin/codeteam-slot`) is one job file in the
queue folder Q. One runner (`bin/codeteam-buildq`) decides which job starts; nothing else starts a queued job. `codeteam-buildq install` generates the runner's launchd plist from the machine's home (SPEC-launchd-labels 1.3).
Design: `zone/docs/build-queue.md`; decisions 134-160 in v2/DECISIONS.md, results in v2/RESULTS.md.

**sccache wrapper.** `bin/sccache-wt/sccache` (the `RUSTC_WRAPPER`) ends by running the sccache binary (`CODETEAM_SCCACHE_BIN`, under Environment knobs below, which also names the fixed `TMPDIR` it sets); that applies only to a call that reaches sccache (a non-incremental compile), not to an incremental one, which runs rustc directly. Tests set the knob to stand in for sccache.

**Paths.** Q is `$CODETEAM_QUEUE_DIR` (land and zone-tool read a leading `~` as HOME; `codeteam-slot` and the runner read it raw until buildq expands it), else `<codeteam>/run/queue`, created 0700 because a queued or running run job holds the
submitter's whole environment. `Q/..` is `<codeteam>/run`. The config is `$CODETEAM_QUEUE_CONF`, else `Q/../queue.toml`; it is read at
every decision, and a missing or unreadable file means the defaults.

**What is in Q.** `Q/<ticket>.json` is a job; `Q/<ticket>.log` is a run job's output; every name starting with `.` is
private (`.lock`, `.runner.lock`, `.<ticket>.json.tmp`, `.fallback-claims`: the tickets of zone-tool's fallback
claims). A reader of Q (the deck, `zone-tool job status`, a waiter)
reads only `*.json` and skips names starting with `.` and `*.tmp`. The ticket is `YYYYmmdd-HHMMSS-` plus 6 hex digits.
Beside Q: `queue.toml` (config), `queue-runner.json` (the runner's state, below), `queue-history.jsonl` (one line per
finished run job: `hkey`, `class`, `cpu_seconds`, `wall_seconds`, `finished`; `hkey` is the job's `key`, or
`"suite " + " ".join(command)` when the key is empty), `buildq-holds.log` (the hold log). The runner appends one JSON line to it each time a queued job's `hold` or `behind` changes (and when a job is first seen held): `{event: "hold", time, ticket, hkey, worktree, hold, behind, value}`. `hold` is `swap`, `unpriced`, `warm`, `tree`, `ceiling` or `budget`, the first that applies; `behind` is the ticket of the running job holding the worktree and port (`tree`) or of the class head when that is another job, else `null`; `value` is what the hold was judged on (for `tree`, the port) and does not count as a change. It keeps a line while its ticket still has a job file or while within `retention_hours`, whichever is longer; `buildq.log` is launchd output for the runner and holds no hold lines. Which job starts and when is unchanged.

**Writing.** A job file is written atomically (a temporary `.<ticket>.json.tmp`, then `os.replace`), mode 0600. Every
read-modify-write of a job file holds an exclusive lock on `Q/.lock`, briefly: never across a wait, a build or a scan of Q.
Readers take no lock. The runner holds `lock(Q/.runner.lock)` while it serves Q: a free lock means no runner serves it.
At an idle exit the runner releases it, rechecks Q once, and exits or retakes it (D506).

**Job file.** Times are epoch seconds except `stopped`, which uses monotonic seconds for signal escalation. A run job is `zone-tool test`; a slot job is a build that `codeteam-slot` runs
once the runner marks it running: it execs `bin/buildq/slot/run_tool.py`, which keeps the pid, runs the tool as its child (a gated xcodebuild under the silence watch), records the tool's exit in the job file and ends the way the tool did. The tool supervisor registers TERM, HUP, USR1, USR2, INT and QUIT only where the platform provides them. It delays forwarding INT and QUIT by 2 seconds; on Windows it registers TERM and INT, with only INT delayed.

| field | meaning |
|---|---|
| `ticket` str | the job's id |
| `kind` | `"run"` or `"slot"` |
| `class` | `"land"`, `"full"`, `"post"`, `"pre"`, `"dev"` |
| `key` str | the record key (run); `"slot <tool>"` (slot) |
| `command` [str] | argv: after `--` for a run job; `[tool, *args]` for a slot job |
| `binary` str | slot: the resolved tool executable when supplied |
| `always` bool | true on a `--always` slot job; it joins no twin and the duplicate sweep never stops it |
| `front` bool | a retried job takes precedence within its class and in the team guarantee; front jobs in a class are ordered by submission time |
| `ting_wait` bool | a slot retry is waiting for Ting; the runner does not start it while true |
| `repeated` bool or null | a Jin run has used its exit-5 repeat; cleared on its exit-4 requeue so the retry retains that repeat |
| `worktree` str or null | the git top level of the submitter's folder |
| `folder` str | slot: the caller's working folder, `str(ports.cwd)`, recorded by `write_job`; slot jobs merge only when it matches, and a job without it, or with a relative folder, never merges |
| `env` {str: str} | run: the submitter's whole environment while the job is queued or running, adopted and fallback jobs included, so a job can be re-run exactly (Bob, Q-18); `{}` once it settles (done or broken, a cancel included), and the runner empties every settled record already in Q when it starts (D560); slot: `{}`. The deck never shows it (S-16) |
| `team` str or null | the first `team-<x>` folder in `worktree`. The runner takes a job's team from this field when it is a non-empty string, else from that folder; a job with neither has no team |
| `session` str or null | `CODETEAM_SESSION`; empty is null |
| `submitted`, `started`, `finished` | `started` and `finished` are null until they happen; a run job's `started` is stamped again just after its process is spawned |
| `pid` int or null | run: the `zone-tool test` child (null from marking to spawn; zone-tool fallback: the submitter's pid from the claim, then the detached child's once it starts); slot: the waiting `codeteam-slot` process, which execs `bin/buildq/slot/run_tool.py` and keeps the pid; `run_tool.py` runs the tool as its child (a gated xcodebuild under its watch); zone-tool's `job wait` and `job submit --wait` read it: a running job whose pid is null (buildq's mark before the spawn) is live to them while a runner serves the queue, and one whose pid names no live process, or a zombie, is gone (see `job wait`) |
| `submitter` int or null | run: the pid of the `zone-tool job submit --wait` process that wrote the job, including `--wait 0`; null when it does not wait or when a bounded wait ends with the job still queued and the submitter clears its own pid. A submitter killed while waiting leaves its pid on the job. A waiting submit that joins an existing no-wait job does not add its pid. The runner settles a queued run job broken if its recorded submitter is gone; an exit-4 requeue clears the submitter. Slot: absent |
| `state` | `"queued"`, `"running"`, `"done"`, `"broken"` |
| `record` str or null | run: the record path; null for a ccjin team's run job (ccjin's receipts are the record); slot: null |
| `cost` float or null | CPU units against the budget; see build-queue.md |
| `estimated_start` float or null | refreshed at each decision, for queued jobs |
| `position` int or null | 1-based place among the queued jobs of the same class, in the class's start order; null once not queued. The team guarantee and the quick lane may start a job ahead of its place |
| `hold` str or null | why a queued job is not starting, written at each decision: `"warm"` (its `warm_lock` is lock-held) or `"swap"` (the guard holds its class); null otherwise and once not queued |
| `warm_lock` str or null | `<git dir>/codeteam-warm.lock`; null when `CODETEAM_WARMING` is set. A held lock keeps the job queued |
| `test_flags` [str] | run: the `zone-tool test` options (`--key`, `--salt`, `--scope`, `--timeout`, `--cached`, `--single`); slot: `[]` |
| `tool` str | run: absolute path of the `zone-tool` that submitted; slot: the wrapped tool's name |
| `record_mtime` float or null | run: the record's mtime just before the start (null if none); a record counts as this run's only when it is newer |
| `exit` int or `"unknown"`; null only while queued or running | how the process ended: its exit code; minus N when signal N killed it; `"unknown"` when no exit was collected (the job never started, the runner adopted it after a restart, its `codeteam-slot` process was gone, or it was cancelled while queued). A slot job records its own exit when its tool ends |
| `exit_reason` str or null | written only at settle, not at submit: `"killed by SIG<NAME>"` when a signal killed the process (a runner, `codeteam-slot` or zone-tool fallback job; `"killed by signal N"` for a number with no name); the cause when `exit` is `"unknown"` (`"cancelled"` for a job `zone-tool job cancel` took out of the queue); null for a plain exit code. `reason` keeps its meaning |
| `result` str or null | the record's `result` (`PASS`, `NO TESTS`, `FAIL`, `HUNG`, `BROKEN`; existing `TIMEOUT` records still read). `BROKEN` denotes an out-of-space phrase match as described above; it never answers `--cached` |
| `reason` str or null | why `broken`, `"fallback: ..."` when the submitter ran it itself, or `"hung: ..."` for a run job the backstop stopped |
| `fallback` bool | the submitter ran it itself because the queue was unavailable; an `--always` job never falls back |
| `answered` bool | only on a `done` run job that `zone-tool test` answered from an existing record instead of running (`--cached` or `--single` found one): true. Its `result` and `exit` are that record's, and the history gets no line |
| `guarantee` str | only on a job the team guarantee or the quick lane started: `"team"` or `"quick"`, written with its `running` mark (a team with a startable job waiting and nothing running starts its first job ahead of the classes, over the budget if need be; then, while fewer than 4 quick jobs run, the oldest startable queued quick job (a cargo slot job, or a run job whose median wall time over at least 3 recorded runs is under 60 s) starts outside the budget; see build-queue.md). A job the classes started has no such key |
| `stopped` float | only after a hung run job's stop: monotonic seconds when SIGTERM was sent (SIGKILL follows on a later decision at least 10 s later) |

States. A submitter writes `queued`. The runner marks `running` (a run job gets its `pid` a moment later), then `done`
or `broken`. A Jin run job's first exit 4, unless stopped by the hang backstop, instead requeues it at the front, clearing its submitter, guarantee and exit-5 repeat marker; a further exit 4 settles it broken. A ccjin slot job's first exit 4 also requeues it for one retry as described under `codeteam-slot`. A submitter or `codeteam-slot` that cannot get a runner marks its own job `running` with `fallback: true`
only while it is still `queued` (a compare-and-swap under `Q/.lock`); an `--always` job instead settles broken with reason `queue fault: <why>`, or `withdrawn: late grant` when its grant arrives at or after its deadline. If the late-grant settlement write fails, the runner reclaims it once the caller is gone. The ordinary fallback runs the work itself (zone-tool: in a detached child in its own session, which marks `done` itself even if the submitter is killed; the submitter settles a child killed before it settles with exit minus the signal number and its `killed by SIG<NAME>` reason; codeteam-slot: in its own process, through `run_tool.py`, which marks `done` with the tool's exit), and marks `done` at the end. When the fallback child starts, its running record gets the child's pid and a `started` stamp read just after spawn; a failed record update leaves the claim pid and stamp. The zone-tool child's environment is the client's plus `CODETEAM_BUILDQ_TICKET`; the zone and share folders go on its `sys.path`, not `PYTHONPATH`, and `run_here` adds `bin` (for `buildq.exit_fields`) last.
`broken` means the job cannot finish: pid null while running and no child of the runner's (reason `the runner stopped before it started this job`); a queued job whose write gave up waiting for `Q/.lock` (reason naming `Q/.lock`); a queued job whose own work raised in 3 decisions running (the error in its reason); a running slot job in either case, once its process is gone; a running run job in either case whose process is over and which no fresh record settles (for ccjin: no exit 0 or 1), with the reason naming `Q/.lock`, or the error; on a ccjin team (the record rule below does not apply: its run job has no record), a run job whose exit is anything but 0 or 1, or a signal (reason `ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check code among them, a kill by signal, or a job the runner adopted after a restart)` as the runner settles it, `ccjin gave no pass or fail verdict` as the fallback's `settle_ccjin` does; 0 settles it done PASS and 1 done FAIL, by `settle_ccjin` too); a run job, one the runner started or one it adopted after a
restart, whose process is gone without a fresh record (the record's mtime not newer than `record_mtime`; reason
`process gone without a fresh record`), whatever the exit code; a run job stopped by the hang backstop whose process is gone (with its `hung:` reason);
a queued slot job or a queued run job with a recorded submitter whose submitter is gone (reason `submitter gone before start`); or a start that failed. The one exception to the record rule is a job `zone-test`
answered from an existing record: the runner skips any number of leading
`--single` wait lines (`zone-test: a run is already going in this worktree; waiting for its result`) in the job's log,
with each read capped at 512 characters. The first other line decides; no later line counts, so the test's own
output cannot claim it. That line matching
`^zone-test: (PASS|FAIL|TIMEOUT) at \d\d:\d\d already recorded` (what `zone-tool test --cached` and `--single` print on a
hit, an exact one or one that restamped the record), together with a record that exists and says PASS or FAIL, makes the
job `done` with that record's result and exit, `answered: true`, and no history line. The line is checked first, so a
restamped (fresh) record is answered too. A submitter's fallback settles its own job by the same rule (zone-tool's child settles it; the submitter settles it only if the job is still `running` after the child exits). A run job
stopped by the backstop stays broken even if a record exists.
A restart settles every job from the files alone; none runs twice.

`bin/swift-test-xcode` supplies end-of-input, not the terminal, to its `xcodebuild` calls, including building, test enumeration and test execution.

**Hang backstop.** The runner judges a run job using the shared hang settings from the job's submitted `env` only,
the environment handed to the child; the runner's own environment does not supply missing settings.
Each ticket's in-memory watch starts at its first observation and uses twice `CODETEAM_HANG_WINDOW`, so
zone-tool's own watchdog gets the first chance to record HUNG. Log size growth counts as output; CPU sampling uses
one process table per decision for all running run jobs, excluding the runner and its subtree. Only a silent,
low-CPU window stops a run job, with TERM then KILL after 10 seconds on a later decision. A restarted runner starts
a fresh watch window. The runner never kills a slot job: its output is not visible to the runner, so it cannot prove
silence under the full hang rule. A gated xcodebuild is ended by its own watch (`bin/buildq/slot/watch_build.py`, run by `run_tool.py`, or by `xcodebuild_watch.py` for a call with no job file)
when it prints nothing and its tree's CPU stays under `CODETEAM_HANG_CPU_PCT` percent of one CPU (1 by default) for `CODETEAM_XCODEBUILD_SILENCE` seconds:
the watch writes `FAILED: <scheme>: xcodebuild printed nothing for <M.m> min (<reason>); last output: <line>` on
stderr, TERMs the tree, signals survivors after 10 s with the platform's kill signal (SIGKILL where available, otherwise SIGTERM), and exits 124. A slot job settles itself `done` with the tool's exit when the tool ends. When its pid is gone or no longer runs its tool, the runner settles it `done` with exit `"unknown"`, only if the job file still says `running`.

**Retention.** The runner removes a `done` or `broken` job and its `.log` once `finished` is older than `retention_hours`
(24).

**The runner's state: `Q/../queue-runner.json`** (not in Q, so every `Q/*.json` is a job). Rewritten
atomically at every decision, and every `CODETEAM_BUILDQ_TICK` while one of the decision's writes waits for `Q/.lock`;
a decision that raises writes no end-of-decision beat, and the next decision writes no wait beat:
`{"pid", "beat" (epoch), "budget", "used" (sum of running costs), "swap", "swap_max", "swap_hold", "teams"}`. `teams` is
`{<team without its "team-" prefix>: {"running": n, "waiting": n}}` for every team with a running or queued job; jobs
with no team count under `"-"`, and `waiting` counts every queued job, held or not. A `beat` older than `CODETEAM_BUILDQ_STALE` (60 s) while the runner lock is held means a hung runner.
What each client does with a hung or missing runner:

- `codeteam-slot`: runs the build itself on any exception on the queue path, with no runner (none alive within
  `CODETEAM_BUILDQ_START_WAIT`), or with a stale beat while its job is still queued.
- `zone-tool job submit`: the same three, and the stale beat counts during `--wait` too, while the job is still queued. While a live running job it sees
  holds the worktree and port, it does not run the test: it prints `WAITING: the runner is not responding and a job is
  running in this worktree; waiting for it before running here` once and retries every tick, up to `--wait` seconds from the submit, counting all its waiting (0: no limit;
  at the limit it prints `WAITING: zone-tool job wait <ticket>` and exits 4); without `--wait` it prints `QUEUED: the runner is not
  responding and a job is running in this worktree; the job stays queued for the runner` once, then the ticket, and the job
  stays queued.
- `zone-tool job wait`: never runs the test; it starts a runner that is gone (waiting for it up to its limit at most), and on a stale beat prints
  `WAITING: the runner is not responding (last beat N s ago)` and exits 4. For a queued job whose runner it cannot start it prints
  `WAITING: the runner could not start: <why>`, then `WAITING: zone-tool job wait <ticket>`, and exits 4; a running job's wait goes on.

Each fallback is a compare-and-swap under `Q/.lock`: it marks the job `running` with `fallback: true` only while the job is
still `queued` (`zone-tool`'s also only while no live running job it sees holds its worktree and port; SPEC.md names
the one start it can miss), and a job the runner already started is the runner's (it is never run twice).

**Starting the runner.** When no runner holds the queue lock, the clients request a start. `zone-tool`
(`lib/dan/zone/start_runner.py`) and `codeteam-slot` (its own copy of `start_runner`, same rule) each start it with `start_runner(Q)`; its optional second argument `agents` defaults to
`~/Library/LaunchAgents`. They run `/bin/launchctl kickstart gui/<uid>/<label>`. `<label>` is the first of
`buildq_labels(root, Q, agents)` (`share/codeteam_buildq_labels.py`), where `root` is the client's own checkout, the one
holding its `bin/codeteam-buildq`: the `Label` of each plist, in name order, that runs that checkout's
`bin/codeteam-buildq` on Q (its `CODETEAM_QUEUE_DIR`, else `root`'s `run/queue`). The first is safe because the runner
lock lets only one runner serve Q. launchd starts the
runner in its own scheduling context, outside the client's process tree and throttled context (Q-31, swift-host-slowdown).
`zone-tool` waits for the lock and a fresh heartbeat; `codeteam-slot` waits for the lock. The runner never signals itself
or its intermediate ancestors, and does not descend through itself, when it stops a hung run job's tree. The job's
own pid is signaled even if it is an ancestor; a signal to a parent does not reach its children.

With no label and no `CODETEAM_BUILDQ_LAUNCH`, nothing is started; the reason names Q, says `no installed launchd job in
<agents> serves it`, and names `CODETEAM_BUILDQ_LAUNCH`. On codeteam-jj the installed job `com.codeteam.codeteam-jj-buildq`
(`com.bob.codeteam-jj-buildq` until creator reinstalls the team's jobs under `com.codeteam.`) serves the `run/queue` of `~/devlop/team-dan/design/dan`, so a client run from that checkout starts it
for that queue with no override.
A submitter falls back to running the build or test with `build queue unavailable` on stderr; `job wait` does not run it.

`CODETEAM_BUILDQ_LAUNCH` selects a program in place of `/bin/launchctl` for any queue, with `CODETEAM_QUEUE_DIR` in its
environment and the arguments `kickstart`, plus `gui/<uid>/<label>` only when a label is
found; with the override and no label there is no target. `zone-tool` reads a leading `~` in it as HOME, as it reads
`CODETEAM_QUEUE_DIR`; `codeteam-slot`'s own copy of `start_runner` reads it as written.
The test seam `zone/tests/fake-launchctl` starts `$CODETEAM_BUILDQ` (default `<repo>/bin/codeteam-buildq`) in the
background, or exits 113 with `Could not find service` if it is not executable. The fake appends the runner output to `buildq.log` beside `CODETEAM_QUEUE_DIR`, or to `/dev/null` when it is unset. Only the fake reads `CODETEAM_BUILDQ`.
When a label was found, a not-loaded job (exit 113 or `Could not find service`) reports that `build-queue runner job
<label>` is not loaded in launchd, and `Bob installs it: launchctl bootstrap gui/<uid> <agents>/<label>.plist`.
Another exit, or a not-loaded answer to a kickstart with no target, reports `cannot start the runner: <command> exited
<rc>: <output>`.
`codeteam-land` reads the label from the installed launchd plists by the same rule: the `Label` of each plist in name
order that runs this checkout's `bin/codeteam-buildq` on the queue (`share/codeteam_buildq_labels.py`,
`buildq_labels`).

**`queue.toml`** (all keys optional; unknown keys such as `load_max` are ignored): `budget` (6; else `CODETEAM_BUILD_BUDGET`),
`swap_max` (0.9), `retention_hours` (24), `slot_cost` (1), `ccjin_slots` (2 concurrent Jin runs across all teams), `land_jobs` (6: a `land` job's least
`CODETEAM_BUILD_JOBS`, whatever the budget gives), and per class `[classes.<c>] guaranteed`, `ceiling` (0 means no ceiling):
`full` 1/1, `post` 1/2, `pre` 1/2, `dev` 1/0. Each key is read on its own: a value of the wrong type or not finite
(`budget = "x"`, `classes = 3`), a whole number too big for a float (a 400-digit integer), or bad TOML, gives that key its
default. A job file that is not JSON or lacks a key the
runner indexes (`ticket`, `kind`, `class`, `state`, `key`, `command`, `submitted`; a run job also `tool`, `env` and `record`,
in every state; a slot job `tool`; and `ticket` must equal the file name) is skipped by the runner and left as it
is. The runner lists and reads Q once per decision and keeps what it wrote in that snapshot, so a job submitted during a
decision is seen at the next (one tick later).

**`zone-tool job`** (run from inside a worktree):

- `job submit [--class land|full|post|pre|dev] [--wait SECONDS|auto] [--key T] [--salt T] [--scope DIR] [--timeout S] [--cached]
  [--single] -- <command>`: queues `zone-tool test` with those options (class as requested, default `dev`; an unknown class exits 2).
  Without `--wait` it prints the ticket alone on one line and exits 0. With `--cached` or `--single`, a record that
  answers is printed as `zone-tool test --cached` prints it, and no job is written (exit 0 without `--wait`; with it, 0 for
  a PASS and 1 otherwise). With `--single`, a queued or running job with the same worktree, key, salt and command answers
  with its ticket; a submit racing an identical one may write its own job (tree_busy serializes the two, and
  `--single` answers the second from the first's record). A test-guard refusal exits 5 whether or not `--wait` is given,
  except a type-check that could not run (the check command exited 5), which exits 7 (COULD_NOT_RUN) the same way,
  with REFUSED on stdout and nothing queued; for a damaged or unreadable guard file the refusal names the file, which is
  left unchanged, and no check runs. A request folder's non-unit-group run of a folder or the lane's whole set (`whole_set_refused`, under `zone-tool test` above; target `--scope DIR`, else the lane's zone) exits 5 the same way: REFUSED on stderr, nothing widened, queued, locked or recorded. `--wait S` then waits like `job wait`: exit 0 when the test
  passed, 1 when it ran and did not (never 3 or
  4), 4 still waiting (last line `WAITING: zone-tool job wait <ticket>`), 3 broken, except that on a ccjin team a job settled broken with exit 8 (no check at its level) exits 8; `--wait 0` waits with no limit. On a ccjin team, when `zone-tool job submit` exits 8 (NO_CHECKS: the run selects no check at its level), it prints `zone-test: SKIPPED (no check at this level)` as its last line, on its own line. Through `make zone-test-one`, make reports Error 8 and exits 2, and this line is how a caller that sees only make's exit tells no check from a failure. No other exit prints it, and neither does an exit 8 on a team that is not ccjin. The text is a contract with land, never reworded. Land's `step_outcome` records a step whose command exits 8 as `SKIPPED` and does not read this line. A running job whose process is gone is answered as `job wait` says below (a zombie counts as gone), whatever the deadline: broken exits 3, and a fresh record makes it done, so the submit exits 0, or 1 for a FAIL record; zone-tool never writes the job file. When the runner cannot start while the job is queued, a `--wait S` wait goes on restarting it until its deadline, and `--wait 0` runs the test here (the fallback below).
  When `held_ticket` verifies a running job held by the caller or an ancestor, including a fallback run's child, it runs `zone-tool test` in-process, with no job file. An empty, stale, unrelated or reused-pid ticket, or a bare `CODETEAM_SLOT_HELD`, does not grant that turn. Otherwise
  a request folder first goes to `widen_request` (below), whose own rules decide (no `CODETEAM_MANIFEST`, `CODETEAM_LANDING=1` and a verified held ticket skip it; a Wuji request folder (one with a land record) is widened only when its widen record says it may be missing paths (its own files, the manifest's digest or its commit changed since the last widen that succeeded) and `folder-widen --check` does not say nothing is missing; any other git folder is widened on every call). When the
  queue is unavailable (any exception on the queue path, no runner, or a stale beat while the job is still queued,
  during `--wait` too) it prints `zone-tool: build queue unavailable (<why>); running the test here` on stderr and runs
  the test itself (once no live running job it sees holds its worktree and port, as above), after marking its job `running` with `fallback: true`, `started` and `record_mtime` (only while still
  `queued`; a job the runner already started carries on as a wait). With a ticket it runs the test in a detached child in its own session (killing the client or its process group does not stop it; the job's `pid` becomes the child's); the child writes the output to the job's log and settles the job; the client waits, settles only if still `running`, then prints the log, then
  the `zone-tool: queued N s, ran M s (job <ticket>)` line and the summary, as `job wait` prints a done job. If the child cannot start, the test runs in the submitting process with its output on the job log; if the log will not open, the output goes to the caller. With no ticket the test runs in the client. A fallback whose test was answered from an existing record (`--cached` or `--single`) is settled
  `answered` by the runner's rule (States, above), with no ran line and the summary `answered from record`. `--wait auto` waits `BASH_DEFAULT_TIMEOUT_MS` / 1000
  less 60 seconds when that variable is set (1740 in a codeteam session), at least 30, else 100.
- `job wait <ticket> [--max SECONDS]` (default: as `--wait auto`, the shell limit less 60 s, at least 30 s, else 100 s): exit 0 DONE (prints the job's log, then, for a job that ran,
  `zone-tool: queued N s, ran M s (job <ticket>)` (D433; `(job <ticket>, build B s)` when the job's record holds a
  numeric `build_seconds`, D585), then `zone-test: <result> (exit N[, <exit_reason>])[; record <path>]`, with `; answered from record <path>` for an `answered` job and no record clause when `record` is null; a job with a non-null `exit_reason` shows it after the code, `(exit -9, killed by SIGKILL)`; a FAIL is still 0; `<result>` is `BROKEN` for a broken job with no result), 4 WAITING
  (`WAITING: queued, number N in class C, estimated start HH:MM` or `unknown`, with `, held: <hold>` added when
  `hold` is set, or `WAITING: running for M min`;
  then `WAITING: zone-tool job wait <ticket>`; for a queued job whose runner cannot be started, `WAITING: the runner could not start: <why>` and then that line),
  3 BROKEN: one line `BROKEN: <reason> (exit N[, <exit_reason>])`, the job's exit as its record holds it (a job broken on exit 8 still gives 3).
  A running job whose process is gone (a zombie counts as gone), or whose pid is null while no runner serves the queue, is answered by the wait whatever `--max`:
  at once when the runner is hung (it holds its lock and has not beaten within `CODETEAM_BUILDQ_STALE`) and the job is not a fallback, else after
  `CODETEAM_BUILDQ_GONE_GRACE` seconds gone. A null pid is never answered while a runner serves the queue and beats. The job file is not written.
  A fresh record (newer than `record_mtime`) makes a job with a pid done (exit 0, as a done job prints) unless it is stopped or a ccjin job. Otherwise the line is
  `BROKEN: <reason> (exit unknown, the runner adopted the job after a restart and could not collect its exit)`, where `<reason>` is the one the runner settles that job with
  (the list under States, above): `the runner stopped before it started this job` for a null pid; the job's own `hung:` reason for a stopped job;
  `ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check code among them, a kill by signal, or a job the runner adopted after a restart)` for a ccjin job; else `process gone without a fresh record`.
  2 no such ticket. A wait that finds the
  runner dead starts it again; on a stale beat it prints `WAITING: the runner is not responding (last beat N s ago)` and
  exits 4. It never runs the test.
- `job status [<ticket>]`: exit 0. First line `budget <used>/<budget> swap <s>/<max>[ HOLD dev]`
  (`runner: not running` without a runner), then one line per queued and running job (with a ticket: that job in any
  state): `<ticket> <class> <state> <team|-> <session|-> <worktree|-> cost=<c> <queued N s|running N s|done exit N[ (<exit_reason>)]|broken: why>`, then ` guarantee=<g>` when the job file has a `guarantee`.

**zone.mk.** `make zone-test` submits class `$(or $(CLASS),full)`, `make zone-test-one` class `$(or $(CLASS),dev)`, each with
`--wait $(ZONE_JOB_WAIT)`. `ZONE_JOB_WAIT` is `auto` by default: the session's own shell limit minus a minute (1740 s
where `BASH_DEFAULT_TIMEOUT_MS` is 1800000, never under 30 s), else 100 s for Claude Code's default 120 s limit. A job
still waiting then makes make fail with zone-tool's exit 4 (make reports "Error 4") and print
`WAITING: zone-tool job wait <ticket>`; `ZONE_JOB_WAIT=0` waits until the job is done (gates and scripts). When zone-tool returns its no-check code on a ccjin team, `make zone-test-one` ends zone-tool's output with the line `zone-test: SKIPPED (no check at this level)` (printed by `zone-tool job submit`, not by zone.mk; see `job submit` above) and keeps zone-tool's exit, so make reports Error 8 and exits 2.
`make zone-test-one` passes its DIR as `--scope`, so a DIR `placeholder_only` accepts records NO TESTS without running
the repo's `test-one` (`zone-tool test`'s `--scope`, above). A DIR of more than one word is refused, exit 2, nothing
submitted. `zone-tool test-one` refuses a DIR holding a comma that is not an existing path the same way: exit 2, one stderr line naming each part to run on its own, nothing run; under `zone-tool test` that exit records FAIL. Next, a request folder's non-unit-group run of a folder or the lane's whole set (`whole_set_refused`, under `zone-tool test` above; target DIR, a file allowed) is refused: REFUSED on stderr, exit 5, nothing run.
`zone-tool test-one` gives its children `CODETEAM_TEST_GROUP` set to the run's group (`CODETEAM_TEST_GROUP`, else
`GROUP`, else `unit`), so `GROUP=integration` alone reaches the tests too; `CODETEAM_TEST_GROUP`'s non-unit value adds
` test-group=<group>` to the `zone-test-one` record key, separate from `GROUP`'s ` group=<group>` term. With kinds by name (zone.mk's own test-one), a `DIR` that is an existing `.py` or `.sh` file of another named kind is keyed ` test-group=<kind>` alone (nothing for `unit`; a `GROUP` term is left out). Unset or
`unit` keeps the existing key, and a pass in one group cannot satisfy another group's whole-run retry guard.
A `ZONE_TEST_ONE_CMD` other than zone.mk's default (`ZONE_TEST_ONE_DEFAULT_CMD`) adds ` cmd=<first 12 hex of the sha256 of the
expanded command>` after the group terms and before the `env:` words, so each command keeps its own record, log and lock;
the default adds nothing. The whole-run guard's unlock and its clearing lines compare no command (cmd= is not a group word), so a
pass that clears it (the test-record `result` row) may come from any command in the same groups, and the clearing lines run with the session's `ZONE_TEST_ONE_CMD`.
`CODETEAM_KINDS_BY_NAME=1` (exactly `1` after stripping) makes `test-one` run only the tests named the group (D494)
and adds ` env:CODETEAM_KINDS_BY_NAME=1` once to the `zone-test-one` key and `zone-test`'s salt, also when
`ZONE_TEST_KEY_VARS` lists it; its records carry `"kinds": "by-name"` and answer only runs with it on, other records
only runs with it off. Test child environments retain names listed as whitespace-separated words in `ZONE_TEST_KEY_VARS`, including listed `CODETEAM_` and `HERDR_` names. Unlisted names with those prefixes are dropped except for the always-kept run context. `MAKEFLAGS`, `MFLAGS`, `MAKELEVEL`, `MAKEOVERRIDES`, `DIR` and `PYTEST_ADDOPTS` are dropped even when listed. This filtering also applies to the Swift test child.
In that mode a planned pytest file whose folder names a kind other than the run's group (`folder_kind` in
`share/codeteam_folder_kind.py`: its deepest `unit`, `integration` or `validation` folder) does not run (except, in a repo with no makefile of its own and with this mode on, `make zone-test-one DIR=<that file>` alone, for an existing `.py` or `.sh` file: zone.mk then runs it with `CODETEAM_TEST_GROUP=<its kind>` and keys it `test-group=<kind>` in place of the run's group words), and neither
does a `.sh` file, found in a tests folder, owned or given as DIR, whose `shell_test_kind` is another kind (its folder's,
else `unit`; none, so it runs in every group, when it expands `$CODETEAM_TEST_GROUP` or `$GROUP`). A script or `.sh`
file directly in a repo test folder runs only in that folder's group when found or owned, with or without this mode,
and in any group when given as DIR. Such a `.py` file (not `conftest.py` or `__init__.py`) runs under pytest when it has test functions and no `__main__` or top-level `sys.exit`/`raise SystemExit` (`_runs_under_pytest`, the rule of orc's jin loops); else, when a sibling `.py` in the same folder (`conftest.py` included) imports it, it is a helper and is not planned; else it runs as `python3 FILE`. Relative imports count with or without spaces around the dot, including `from .import helper`, `from.import helper`, `from.helper import name` and parenthesized import lists. With or without this mode, an owned pytest file or folder (a
`CODETEAM_OWNS` entry of a `DIR=.` run) whose kind (`folder_kind`; for a folder, its own kind) is a named kind other
than the run's group does not run either: each of its pytest test files is skipped with that kind. The run lists each skipped file in a `skipped N test file(s) in <folder>: the
<kind> group's, and this run is <group>; run them with CODETEAM_TEST_GROUP=<kind>` line. A `make zone-test-one` of one such file as DIR sets that variable itself; with `CODETEAM_TEST_GROUP` on make's command line it is refused (exit 2, nothing submitted) with the environment spelling to use. For a folder run whose own
folder names no kind, with or without this mode and whether or not the folder is owned, pytest gets `--ignore=<folder>` for every folder below it that starts another kind's tests, so it never collects them; each file left out is listed in that run's skipped line. A folder of this group's tests under such
an ignored folder runs as a leg of its own. In a non-unit run, a folder that holds unnamed test files and this group's
tests splits into legs: the folder itself, also ignoring this group's folders, so it collects only the unnamed files
(with this mode, the kinds plugin's unit probe gets the same `--ignore` words and re-collects only those); then each folder of this
group's tests as a leg of its own, which holds no unnamed items and so has no probe. Every pytest leg of the run
shares the `--ignore` words; pytest never applies `--ignore` to a leg's own path arguments. A unit run is never split:
it never probes. With this mode, in a non-unit run the unnamed files are still collected twice, by their leg and by the plugin's probe.
Every pytest command `test-one` runs is `<py> -m pytest -q -p no:cacheprovider --durations=0 --durations-min=0
--rootdir=. <kinds plugin words> <PYTEST_ADDOPTS words> <--ignore words> <PYTEST_ARGS words> <paths>`. `--rootdir=.`
sets every leg's rootdir to the repo root (a `--rootdir` in `PYTEST_ARGS` or `PYTEST_ADDOPTS` comes later and wins),
whatever config files appear, so nodeids are repo-relative; the record's `file_seconds` (test records, above) is read
from the durations lines.
`PYTEST_ARGS` and `PYTEST_ADDOPTS`, when non-empty after stripping whitespace, append ` pytest=<value>` and
` pytest-addopts=<value>` before the group terms; unset, empty or whitespace-only values leave the key unchanged.
For a Swift package DIR and no pytest arguments, `zone-tool test-one` takes `SWIFT_TEST_ARGS="--filter Suite"`
to run only that suite. It reads literal test targets from `Package.swift` and looks for the suite declaration
in their Swift sources. Each matching unit or integration target gets its own target-qualified filter with
`GROUP` and `CODETEAM_TEST_GROUP` set for that child. If neither group runs a test, a successful but empty
selection prints `test-one: <DIR>: the filter selected no test` and exits 6.
`PYTEST_ARGS` can reach a repo Makefile's `test-one`; zone.mk's own narrows its run by it, and a value shlex cannot
split is refused (exit 2). When some of its words name pytest files (a word whose path part before any `::` is an
existing `.py` file, of any name, whose path resolves inside the repo root), DIR is still checked but nothing is
planned: the run, in the run's group, runs those files, each file and `::` part once, in the order given, with the other words, as
planned files run (two spellings of one file and `::` part, such as `pkg/t.py` and `./pkg/t.py`, are one: the first
runs and the others are passed to pytest nowhere): one pytest process per folder's files (with `--continue-on-collection-errors` for two or more), so a
`FAIL` line names the files that failed; a word with a `::` part is a process of its own. When any named file's group (`folder_kind`, `unit` for none) is not the run's,
the run is refused: exit 2, with one stderr line naming each such file, its group and `run them with
CODETEAM_TEST_GROUP=<group>`. Otherwise its words join each pytest command before the test
paths, and while it is non-blank the scripts and `.sh` files do not run. An exported
`PYTEST_ADDOPTS` reaches zone.mk's pytest as command-line options, not the scripts' environment; a repo Makefile controls whether it reaches pytest there. The labels distinguish these from
unlabelled SWIFT/CARGO terms, with two accepted collision limits: values containing label words can still collide,
and `zone-tool job submit` collapses whitespace in `--key`, so values differing only in inner whitespace share a record.
Either variable with a non-whitespace value makes the key a filtered run for zone-tool's whole-run guard: `_key_parts` treats any word
after `one DIR` other than `owns=`, `group=`, `test-group=`, `cmd=` or `env:` metadata as a filter.

The leg plan is `plan_legs(path, rel, owned, group, kinds, *, ports) -> (runs, skipped, words)` in
`dan.zone.plan_legs`, for one path per call. It calls `plan_tests`, then splits by kind, skipping individually named
files by group when `kinds` or `owned` is true. `zone-tool test-one` calls it once per DIR path and deduplicates
runs and ignore words across paths. For an owned path, the planner resolves the path and tree through the files port and uses the real path and tree-relative path when the real path remains inside the real tree; on `OSError` or an outside result it keeps the original values. Land binds the ports in `dan.program.zone.land_zone` and takes the runs.

Land's bound `real_rel(path, rel)` applies the planner's real-path rule: it returns the real path and its path relative to the real tree when it stays inside that tree, otherwise the inputs unchanged.

Land's bound `root_plan(path, rel, group, kinds)` returns `(legs, words, whole, pytest_files)` for one root. It applies the same real-path handling regardless of ownership and lists the sorted pytest test paths relative to the root using `pytest_walk` and `TEST_ONE_SKIP_DIRS`. For a Cargo or Swift manifest at the root, legs and words are empty and `whole` is true when the root's folder kind is unclassified or matches the group. Otherwise it plans the root as unowned: `whole` is true if a shell, script or scoped cargo leg is present, or if the walk finds a non-ignored test folder selected for the group. With `kinds` true and a non-unit group, only that group's folders select the root; otherwise unclassified folders also select it.

**A nested Rust test folder** (creator #18642, Bob's approval; ADR 2079). An owned folder with no `Cargo.toml` of its own, under a Cargo package, plans one leg `('cargo', <package root, tree-relative>, <targets tuple>)`, shaped like the Swift leg. The package is found by its manifest and layout, never from the crate's name. The nearest Cargo manifest above the folder must parse and contain a `[package]` table; a virtual workspace is not a package, and when the nearest manifest has no `[package]` table there is no leg and the folder is reported empty, as below. The worktree root can be the package. `targets` are sorted, deduplicated names of test targets whose resolved sources lie under the folder. Explicit `[[test]]` entries supply a name and source path; without `path`, the first existing source of `tests/<name>.rs` and `tests/<name>/main.rs` is used. Entries without a string name or an existing source contribute no target. Automatic discovery is enabled unless `[package] autotests = false` and finds `tests/*.rs` and `tests/*/main.rs`, named by file stem or containing folder respectively. A valid declared target supersedes an automatic target with the same name or resolved source path, even if the declared source lies outside the folder. When no target lies under the folder, there is no leg: the folder is reported as empty (`no tests`, exit 0), and it is never run as `--tests` or as the whole package, so no unrelated sibling runs (Bob #18643; ADR 2079 amendment 2). The leg runs as `make zone-test-one` runs a crate root today, through `bin/cargo` (the build queue): `cargo test --manifest-path <package>/Cargo.toml --test <t>...`. A package gets one leg per run: owned folders under one package merge their targets, and when the package root is planned too, the nested cargo leg is omitted. In zone-tool the package root plans no cargo leg: its own run is the whole-package run. Land's contract is the existing target: its landing step for such a folder is `make zone-test-one DIR=<that folder>`, with no `CARGO_TEST_ARGS` of its own, and the cargo leg is how zone-tool carries that out. `root_plan` answers the folder as it answers a package (`whole` true), and land drops the nested step when the enclosing crate is selected too, so nothing runs twice (`roots_of_group`, `step_folders`, `changed_roots`). A plan whose targets already match today's valid results keeps them identical; no unrelated sibling folder runs.

`dan.zone.pytest_walk.pytest_walk(folder, *, skip_dirs, ports)` yields each visited folder's path relative to
`folder` and its sorted pytest test names. It visits subfolders in sorted order, skipping dot folders and names in
`skip_dirs`; zone-tool passes `TEST_ONE_SKIP_DIRS`. The shared `dan.paths.skipped_folder.skipped_folder(name, skip_dirs=frozenset())` predicate returns true when a folder name starts with `.` or is in `skip_dirs`, with case-sensitive membership. `is_nested_test` and the RIT root walk use this predicate too. The pytest and cargo-group walks share `dan.zone.storage.pruned_walk`, which lazily yields each visited folder's relative path and files, pruning dot folders and the supplied skip set and visiting subfolders in sorted order.

`ZoneContext` omits `env` from its representation, so the `repr` and `str` of
`LocalZone`, `Ports` and land's zone-port bindings do not expose the zone
environment.

**zone-check.** `make zone-check DIR=<path>` runs `zone-tool check --all-groups <DIR>` when neither `GROUP` nor
`TARGET` is on make's command line, else `zone-tool check <DIR>`. It is the type-check also used by the test
submission guard. The guard skips it for joined jobs, verified held build-queue or slot tickets, and landings, as well as recorded answers. An unverified ticket does not skip the guard.
It uses the manifest's `ZONE_CHECK_CMD` if set, else the product Makefile's `check` target if present, else no check.
`ZONE_CHECK_GROUP_BLIND=1` (default unset) in a team's manifest env declares that its `ZONE_CHECK_CMD` does not read `GROUP`;
it is honoured only when `ZONE_CHECK_CMD` is set and no `TARGET` is given.
`ZONE_CHECK=0` turns it off. `zone-tool check` exits 0 when the check is clean or the team has none, 1 when it fails,
and 7 (COULD_NOT_RUN) when the check command exits 5 (it could not run); it then prints the verdict lines and
`zone-check: could not run (<command>)`. It exits 5 (REFUSED) when the folder's Wuji record
(`wuji-folder.json` in its git dir) cannot be read or decoded, or is refused by shared's `dan.paths.read_folder_record`: invalid or deeply nested JSON, a non-object, an unknown or missing kind, a non-string or missing zone, path lists that are not lists of strings, or a present `base` that is not a lowercase 40-hex commit id. It also exits 5 when the folder's `.git` file exists but cannot be read, or the record's existence cannot be checked. It prints one line to stderr naming the fault's path, the reason and that the folder needs cutting again; a record fault names the path from the `.git` gitdir line before resolving it. The record is read before the git dir is resolved, so a faulty record refuses even if resolving the directory would fail. A missing record, a valid record of kind `zone` or `attempt`, or a request record whose git dir cannot be resolved means the folder is not a Wuji request folder.

A `TARGET=<rustup triple>` on the make command line (`make zone-check DIR=<crate> TARGET=x86_64-unknown-linux-gnu`),
with `DIR` a crate, makes that call a cross check: `<zone-tool's checkout>/bin/cargo check
--manifest-path <DIR>/Cargo.toml --all-targets --target <triple>`, run at the repo root through the build queue
(`bin/cargo` execs `codeteam-slot`).
It replaces `ZONE_CHECK_CMD` and `make check` for that call, with no `CODETEAM_OWNS` path expansion; `ZONE_CHECK=0`
still turns it off. Its stored result's scope gains ` target=<triple>` after any ` group=` part, so a cross check's
clean result never answers a native check or another triple. Only a command-line `TARGET` counts: zone.mk passes it
to `zone-tool check` as `ZONE_CHECK_TARGET` (empty otherwise), and `zone-tool check` reads only `ZONE_CHECK_TARGET`,
never the environment's `TARGET`, so a `TARGET` in the environment (one land's, or any process's) changes nothing.
The pre-test check in `job submit` never uses `TARGET`.
`--all-groups` with no target runs the check with `GROUP` removed from its environment, so the product's `make check`
compiles every group the package has a test folder for. Its clean result is kept under the scope ` group=all`. With `ZONE_CHECK_GROUP_BLIND=1`, `ZONE_CHECK_CMD` set and no
`TARGET`, it is kept under the DIR's scope with no ` group=` part, which the unit and other-group checks of that DIR share,
so the pre-test check on the unchanged tree is answered from it and the command runs once. Any other value, or no
`ZONE_CHECK_CMD` (the `make check` fallback), keeps both scopes. A
`GROUP` or `CODETEAM_TEST_GROUP` in the environment doesn't change this, and with a `TARGET`, `--all-groups` changes
nothing.

**Request folder widen.** Before the check, and before `job submit` queues its test, zone-tool hands the request folder to `widen_request`, whose own rules decide:
`lib/dan/zone/widen_request.py` `widen_request` runs `codeteam-land <CODETEAM_MANIFEST> folder-widen <folder
name> --tree <root>` and prints its stdout as is; its stderr passes straight through as it is written. It is skipped for a root with no `.git` entry, for a Wuji request folder (one with a land record) whose widen record matches the folder as it is now (`widen_needed` is False) or whose `folder-widen --check` exits 0 (no record is written then; one is written only after a widen that exits 0), without `CODETEAM_MANIFEST`, when the manifest cannot be read,
under `CODETEAM_LANDING=1` or when `held_ticket` verifies a running job held by the caller or an ancestor. An invalid or empty ticket does not skip the widen. Best effort: a failed widen then prints one stderr line `zone-tool: request folder not widened: exit N (the widen's stderr is above)` (or the OSError text when the child cannot start), and the check or submit goes on. An unknown `[land] history` in the manifest raises
`JjError` before the widen starts, not a stderr line.

With `ZONE_CHECK_CMD`, DIR's paths are separate arguments: the command runs as
`sh -c '<ZONE_CHECK_CMD> "$@"' zone-check <paths...>`. `ZONE_CHECK_CMD` must accept a list of path arguments after it;
`bin/py-syntax-check` takes paths, compiles the tracked and the untracked, not-ignored `.py` files under them, and skips a tracked path no longer on disk. Paths are never pasted into the command
string. A `DIR` resolving to the repo root (`.` or `./`) means the lane's owned paths: each `CODETEAM_OWNS` entry
glob-expanded from the root, as for `test-one`. With no non-empty `CODETEAM_OWNS` entries the command gets no arguments;
`bin/py-syntax-check` then checks the whole repo. When non-empty entries match nothing, the check is clean without
running. Any other `DIR` is passed as given. The `make check` fallback gets no argument, since make would treat it as a
target; it sees `DIR` through the environment. Either kind of check also gets `GROUP` there, except under `--all-groups` with no target, which gets none: the caller's, else the
run's group (`unit` unless `CODETEAM_TEST_GROUP` or `GROUP` says otherwise). A direct `zone-tool check` (land's compile
step) and the pre-test check in `job submit` pass that `GROUP`. The command or Makefile determines what is
actually checked. A stock linter can be the command if it takes the path arguments (one that works per crate or package
maps the paths itself); a finding (any non-zero exit but 5) fails the check, so the test run is refused.

A check that exits 5 could not run: that is not a failure of the code, no check result is kept, and `job submit`
refuses with REFUSED on stdout (the text says "could not run") and exit 7 (COULD_NOT_RUN), the check's verdict lines
shown, to be submitted again once the check can run. land's `tool-check` exits 5 when `cctao` (or `check_command`)
exited 5, so a `ZONE_CHECK_CMD` ending in it leads zone-tool to exit 7; its exit 2 (any other could-not-run cause) fails the check, as any other non-zero exit does.

The check prints its verdict, not its output: the last non-empty line of stdout, then of stderr, then
`zone-check: full output: <path>`. The path is `codeteam-check-output.txt` in the worktree's git dir, holding stdout then
stderr and rewritten on each run of the command.

The latest result is stored in the worktree's git dir (`codeteam-test-guards.json`), keyed by tree hash, normalized
`DIR` and the command run (`ZONE_CHECK_CMD` with its paths, or `make --no-print-directory check`), plus `CODETEAM_OWNS`
at the root, plus ` group=<group>` when the run's group is not `unit` (` group=all` for `--all-groups` with no target; neither part when `ZONE_CHECK_GROUP_BLIND=1` with `ZONE_CHECK_CMD` set and no target) and ` target=<triple>` for a cross check. It also stores the checker: a digest of the check's shell text (for `make check`, what `make -n check` prints) and of every file its words name, except output-redirect targets (each file once, by its path, contents and committed git repo tree; a word with no slash names both the file in the check's directory and the PATH program; a word with `=` also names its value; a file that cannot be read gives a fixed marker; a word that names no file adds nothing). Not covered: a program reached only through a variable at run time or a path relative to a `cd`, imports from outside a file's repo, uncommitted edits to imported modules, a program a named file starts, a module run with -m, a toolchain behind a proxy (rustup's cargo) beyond the cross check's `rustc -vV`, a quoted path with a space in a text shlex cannot split, a glob or `~` word (joined to the check's directory literally, never expanded), and a heredoc body holding a quote (its quote characters are read as quotes). For a `TARGET` cross check the digest also covers the toolchain `rustc -vV` reports. A stored result without a command or without a checker is not reused. Only a clean result is reused, and only for the same tree, scope, command and checker; a check on another tree drops it, and a check of the same scope with another command or checker replaces it. As with
every zone target, `DIR` values containing whitespace or `;` are not supported.

**Environment knobs** (defaults are production): `CODETEAM_QUEUE_DIR` (land and zone-tool read a leading `~` as HOME), `CODETEAM_QUEUE_CONF`, `CODETEAM_BUILD_BUDGET`
(budget when `queue.toml` has none); `CODETEAM_BUILDQ_TICK` (seconds between decisions and polls, 1.0);
`CODETEAM_BUILDQ_IDLE_EXIT` (seconds of an empty queue before the runner exits, 0 = never);
`CODETEAM_BUILDQ_LOAD_FILE` (a file whose second whitespace-separated word is the swap fraction, read instead of the machine; the first word is ignored; a missing second word gives 0.0, and an unreadable file or invalid fraction falls back to the machine);
`CODETEAM_BUILDQ_START_WAIT` (seconds a client waits for a runner it started, 10; `zone-tool job submit --wait` and `job wait --max` stop at their limit if sooner); `CODETEAM_BUILDQ_STALE` (60);
`CODETEAM_BUILDQ_LOCK_WAIT` (seconds a runner write waits for `Q/.lock` before it gives up; 30 by default; 0 or less gives up at once; a value above `threading.TIMEOUT_MAX` is clamped to it; a value that is not a finite number gives 30);
`CODETEAM_BUILDQ_GONE_GRACE` (seconds zone-tool's `job wait` and `job submit --wait` watch a running job's gone process before answering it, 10; the answer is at once, not after this, when the runner is hung and the job is not a fallback);
`CODETEAM_BUILDQ_LAUNCH` (launchctl substitute for any queue; zone-tool reads a leading `~` as HOME; with no installed job serving the queue, it is run with `kickstart` and no target); `CODETEAM_BUILDQ` (runner used only by the test fake,
default `<repo>/bin/codeteam-buildq`); `CODETEAM_JOBS_PER_SLOT` (compiler jobs per build, 4);
`CODETEAM_SLOT_CLASS` (when not empty, the class of a `bin/codeteam-slot` job, over `slot_class`'s own choice; below);
`CODETEAM_XCODEBUILD_SILENCE` (seconds of silence and low CPU before the watch ends a gated xcodebuild, 1200; a value that is not a number, not finite or not above 0 gives the default);
`CODETEAM_SCCACHE_BIN` (the sccache binary `bin/sccache-wt/sccache` runs, else `/opt/homebrew/bin/sccache`; a leading `~/` is expanded against HOME; for a call that reaches sccache the wrapper also sets its own fixed `TMPDIR`, `~/Library/Caches/codeteam-sccache-tmp`, so the shared sccache server never keeps a session's scratch `TMPDIR`); `ZONE_CHECK_GROUP_BLIND` (unset; `1` in a team's manifest env declares that its `ZONE_CHECK_CMD` does not read `GROUP`; honoured only when `ZONE_CHECK_CMD` is set and no `TARGET` is given; see zone-check).

**`bin/codeteam-slot`.** A gated command writes a slot job, makes sure a runner runs, waits until the job is
`running`, sets `CODETEAM_SLOT_HELD=1` and `CODETEAM_SLOT_TICKET` to its ticket, and runs the tool as its child (a gated xcodebuild under the silence watch), records its exit in the job file and ends the way the tool did. A gated command inherits a turn only when `CODETEAM_SLOT_TICKET` or `CODETEAM_BUILDQ_TICKET` names a running job whose holder is alive with its recorded start time and is the calling process or an ancestor. A bare `CODETEAM_SLOT_HELD` does not admit it; a missing or invalid ticket takes a new turn. An inherited turn creates no new slot job. A nested `ccjin prove` also runs in place under a fallback job that `held_ticket` verifies: it is running, has a recorded start, and its holder is alive and is the caller or an ancestor. An unverified fallback, including one with a dead, reused or unrelated holder, still queues. A command that is not gated runs at once. A call that only asks for information runs at once, ungated: xcodebuild with one of its info flags
(`XCODEBUILD_INFO` in `bin/codeteam-slot`), and cargo with one of `--version`, `-V` or `--help` (`CARGO_INFO` in
`bin/codeteam-slot`) before any `--`, whatever the subcommand (`cargo clippy --version` runs ungated); flags after `--`
belong to the built program, so `cargo run -- --version` still builds. While its job is queued it says once that the
worktree is still being warmed when `hold` is `"warm"`. Any fault on the queue path, no runner, or a stale beat while the
job is still queued runs the build at once and says so on stderr, except that ccjin does not fall back past its admission limit. Identical queued slot jobs in the same worktree and working folder merge when the existing owner is alive: the joined caller takes the job's final exit, or resubmits if the queued owner dies or the job breaks before starting. A ccjin slot job's first exit 4 requeues that same job at the front with `ting_wait`, and the client waits for `ccting status --json` without holding a slot. Once ready it clears the marker, waits for admission and runs once more; the second exit, including 4, is recorded. Queue failure during the retry ends the client with exit 4; recording that exit is attempted with bounded writes. `CODETEAM_CCTING` selects the status executable, defaulting to `ccting`. It writes no slot lock files and reads neither `CODETEAM_COMPILE_SLOTS` nor `CODETEAM_SLOT_DIR`. The job's class (`slot_class`) is
`CODETEAM_SLOT_CLASS` when that is set and not empty; else, with `CODETEAM_LANDING=1`, `full` when `CODETEAM_TEST_GROUP` is `validation` and `land` otherwise; else `dev`.
`codeteam-slot --always [--deadline SECONDS] -- ARGV` runs ARGV at most once, never unqueued. It inherits a verified running ticket only when that job is not a fallback; otherwise it takes its own turn. The deadline is a positive finite number measured from submission. A grant at or after it exits 4 without starting ARGV. An admission fault exits 7; when the queue has settled the job while ARGV ran, exit 7 says ARGV started and was stopped, and a retry is not known to be safe. Other slot-owned exit 7 cases say ARGV did not start. Bad or refused calls exit 2; otherwise ARGV's exit passes through. A bare executable is looked up on PATH and then in `~/.local/bin`, skipping slot wrappers. The gated tools use their gated form rather than `--always`.

Tool lookup uses `real_tool_on_path(files, name, path_text, skip=())` to return the first executable on the supplied PATH outside the skipped resolved directories and outside slot wrappers, or `None`. `is_slot_wrapper(files, path)` resolves the path and identifies a wrapper by the resolved name `codeteam-slot` or that byte string in its first 4096 bytes; an unreadable file is not identified as a wrapper. Slot lookup appends `~/.cargo/bin` to PATH, skips the repository's `bin` directory and raises `ToolNotFound` if no real tool is found. For `ccjin`, an absolute `ZONE_CCJIN` that is not a slot wrapper takes precedence.

A cargo call (gated or not) whose git top level is a request folder, `<root>/wo/<zone>/<order>` under a `team-*` root (`request_folder` in `bin/codeteam-slot`), runs with `CARGO_INCREMENTAL=0` whatever the manifest says; in any other folder (a zone folder, a landing tree) the caller's value stands.
`python3 -m buildq.watchdog.clear_incremental` (run from a checkout's `bin/`) is the one-time clear of the `incremental` folders under `cargo-target` in each Rust team's `jj-integration` and request trees (a Rust team is one whose manifest sets `CODETEAM_CARGO_TARGET=1`); it is not part of the watchdog's pass. Its output lines are `freed BYTES FOLDER` for each folder removed; `skipped TREE: a build is queued or running` for a tree with a build queued or running, which is left whole; `skipped ROOT: no build queue at Q` for a team whose last queue folder is missing; and last `freed TOTAL bytes in total`.

### The warm lock's holder record (settled S-15)

`share/claude-hooks/worktree-create.py` writes one JSON object on one line, ending in a newline, over the contents of
`<git dir>/codeteam-warm.lock` (truncate, then write) through the held lock fd once the detached warm has started:
`{"pid": int, "team": str|null, "session": str|null, "worktree": str|null, "tool": "warm", "since": int}`. `pid` is the
detached warm's (the `python -c` wrapper that runs `make warm`), `since` is epoch seconds, `team` is the first `team-<x>`
folder in the worktree's path, `session` is `CODETEAM_SESSION` (an empty value counts as null).

The hook passes the held warm lock to `spawn_detached(lock=token)`. On Windows, if that call raises `ProcessError`, it starts the warmer again without the hand-over, so the lock does not bound the warmer's lifetime. On other platforms that error is a failed start. The holder record remains best effort in either case. The hook reads the platform from its `Session`: production construction passes `sys.platform`, while the keyword-only `platform` argument defaults to `linux`. The `hook_inputs` test helper also accepts `platform` and defaults it to `linux`; it gives its fake process the same fake files so lock hand-overs are lent in hook tests.

Best effort: any error building or writing the record is swallowed, and the warm goes on as it would without it. Nothing
clears the record, so it outlives its holder; a reader counts it only while its `pid` is alive. The write is not atomic,
so a reader can see an empty file or the previous holder's record for a moment; an empty, old-format or unreadable file
means unknown. The lock is the only truth: the runner probes it (try, release at once) to keep a job queued while its
worktree is still being warmed, and readers never take, test or release it for any other reason.

`CODETEAM_EXCHANGE` is the exchange worktree `zone-tool warm` also clones from; a leading `~` is read as HOME.

Tests: `tests/zone/unit/test_zone_tool_buildq_launch.py` (zone-tool's kickstart and its label from the installed plists, the no-job reason, override and errors), `tests/zone/unit/test_zone_tool_start_runner.py` (a leading `~` in the override expands to HOME), `bin/buildq/runner/tests/test_slot_start_runner.py` (the same for `codeteam-slot`), `bin/buildq/runner/tests/test_buildq_team_slot.py`
(the team guarantee, the quick lane and the heartbeat's `teams`), `tests/zone/unit/test_zone_tool_job_line.py` (the status line's `guarantee`),
`tests/unit/test_codeteam_job_team.py`, `test_codeteam_team_slot.py`, `test_codeteam_team_counts.py`, `test_codeteam_startable.py`, `test_codeteam_class_pick.py`, `test_codeteam_pool_admits.py` (the share modules), `zone/tests/buildq-sched.sh`, `buildq-restart.sh`, `bin/buildq/runner/tests/test_buildq_install.py`, `buildq-e2e.sh` (the runner),
`tests/zone/unit/test_queue_commands.py`, `tests/zone/unit/test_queue_fallback.py`, `tests/zone/validation/test_make_job.py` (the verbs and make targets), `slot-queue.sh`, `slot-record.sh` (codeteam-slot),
`zone/tests/test_warm_lock_record.py` (the warm lock record, unit group).

### share/claude-hooks/agent-effort-guard.py: the bake-off exception (settled S-8, amended by R-30)

The hook runs as a PreToolUse hook on `Agent|Task`. It drops `model` and `effort` from every subagent start through
`updatedInput`, allows the call, and logs each drop. A pending restart mark does not refuse an Agent or Task start;
the loop may restart the seat when it becomes idle. The one exception to the drop is a `subagent_type` of exactly
`bakeoff-worker` (`BAKEOFF_AGENT` in `share/claude-hooks/effort_guard_bakeoff.py`): its `model` passes through
unchecked, and its `effort` is kept when it is exactly `medium`, `high` or `xhigh` (case-sensitive; `BAKEOFF_EFFORTS`
and `bakeoff_effort` in the same file). Any other effort is dropped through `updatedInput`, so the agent file's effort
applies; a bakeoff-worker start is never refused for its model or effort, and with nothing dropped its input passes
unchanged (no hook output). Every bakeoff-worker start that is not refused writes one JSON row
`{t, session, agent, description, model, action: "kept", effort, effort_action}`, where `model` is the value given or
`"no model given"`, `effort` is the value given (kept or dropped) or `"no effort given"` (absent or `""`), and
`effort_action` is `"kept"`, `"dropped"` or `"none"`. A prefixed or look-alike name (such as `x:bakeoff-worker`) gets
the normal drop of both.

The log is `<CODETEAM_HOME>/scratchpad/usage/agent-effort-guard.log`; with `CODETEAM_HOME` unset it is
`scratchpad/usage/agent-effort-guard.log` under the hook's own repo (`Path(__file__).resolve().parents[2]`). Missing
folders are created and write errors are ignored. On the installed Claude Code (2.1.321) the Agent tool's `model`
field accepts only `sonnet`, `opus`, `haiku` and `fable`. On the same install (hand-checked 2026-11-12) its `effort`
field takes `low`, `medium`, `high`, `xhigh` and `max`, and `medium`, `high` and `xhigh` each reached the hook as given.

Tests: integration `zone/tests/integration/test_agent_effort_guard_hook.py` (25 cases that run the hook as a subprocess);
restart-mark behavior: `tests/runtime/test_zone_restart_refuse.py` (4 cases that run the hook's `main` in process).

### share/claude-hooks/zone-guard.py: the hotfix notice file

Hotfix notice file. The zone guard reads a hotfix notice for a request at `<team root>/land/wo/<request>.hotfix-notice`,
beside the request's record `<request>.json` (as with `<request>.bounce.txt`); land's code does not write it yet. Plain
UTF-8, shown verbatim and whole. The zone guard's PostToolUse hook shows it once to that request's lead (agent type
`request-lead`) at the lead's next tool call whose cwd or paths lie in the request folder `<team root>/wo/<lane>/<request>`.
The request name is that folder's name. Before reading, the hook renames the file to
`<request>.hotfix-notice.shown`; if the rename fails, nothing is shown. A later notice is a new
`<request>.hotfix-notice` and is shown in turn. Without the team root or lane in the hook's environment, nothing is shown.

### bin/codeteam-land: docs landing and staged squashes

`docs-land <wo> [--job ID]` squashes a staff-as-orc docs request alone. It
notes the squash, request and `--job` ID (null without `--job`) in
`land/docs-landed.jsonl` before the approval checks; a note failure is reported on stderr. A refused
squash is withdrawn, but its note remains. The first failing check is named:
no request commits, a subject without the `docs: follow squash` prefix, a
squash that is not comment-only, or a squash that does not merge cleanly.
The subject check examines non-merge request commits reachable from the squash's
source but not from its first parent or the recorded zone boundary; it also
excludes merged side histories. A stale boundary therefore cannot pull commits
already reachable from the first parent into the check.
Published docs rows in that file carry `id`, `time`, `commit`, `squash`,
`kind` and `job`; the reader skips notes without an `id` and returns an empty
list when the file is missing. `kind` is `fix` for a review-fix job and `docs`
otherwise.

`docs-done <id>`, and the publish of a direct docs follow-up, remove each noted
docs request folder whose squash is published and whose job is done or absent.
Removal requires a passing zone/orc ZIT run holding the published commit, its
commit read back on `[land] zone_remote`, and a folder with no uncommitted
changes. Land uses the newest passing run that holds the commit and takes
`folder-remove --force`'s steps, preserving a unique tip at a checkpoint ref;
the record is retired with `removed_by` set to `docs-done` or `publish`. A
folder failing a check is kept with one `kept <wo>: …` line and retried on the
next `docs-done` or direct landing. Notes without a request and unpublished or
withdrawn squashes are skipped.

Cleanup recognizes only ZIT log rows whose `passed` field is exactly true. Jin-backed
runs now record that field; older rows without it do not qualify. The request branch
is left for ccwuji's drop. When a docs-seat squash is published, its docs-landed row
is recorded before cleanup. A cleanup error does not undo the record: it names the
error and says a later `docs-done` or docs-seat publish retries, or `folder-remove
<request>` removes one folder now.

While a zone's squash is a landed, unpublished integration member, `squash`
refuses its rework and `approve` refuses a different patch, both with exit 5.
An approval at another commit with the same patch is re-recorded for the
landed member. Send-back remains available; after publication or back-out the
rework and approval restrictions no longer apply.

### bin/codeteam-land: the review after each publish (v5.5; R-36, S-29)

Nagatha reviews each published squash (SPEC v5.5 §9 step 6, R-36). The squash's change ID stands where v5.4 has the
feature: in the ask, in filing and listing findings, in marking the review done and in the layer check (S-29 item 1).
There is no feature record, no round and no feature wait. The tool findings, `findings` and `findings-count` entries
apply on v5.4 and v5.5 alike; the rest applies when the team is on v5.5, and every v5.4 path is unchanged. `<m>` is the manifest; `<change>` is a published squash's full change ID or a unique prefix
of one (two different published change IDs matching a prefix: refused as ambiguous). Two records in the tool's
`land/` folder hold its state: `v55-fixes.json` and `v55-reviewed.jsonl`.

When `codeteam-land <m> show <change>` finds no squash ref for a change, it
looks for an exact full change ID in the published rows. If those rows name one
distinct landed commit, it prints that commit's diff against its first parent;
the row's commit is used when `landed` is absent. No match or more than one
landed commit is refused with exit 5. For a published change,
`show <change> --since-approval` is refused with exit 5 and
`<change>: published; no approval diff`. Other revision-resolution errors do not
use the published fallback.

- **The ask.** After the publish is recorded, `bin/land_v55/publish_landing.py` sends one REQUEST to each name in
  `owners(team)` (Nagatha when she is on the team), when `[review_after]` is enabled. It names the change ID, its
  zone, the base and the published commit, gives the commands below (with `git -C <repo> diff <commit>^ <commit>`),
  and says nothing waits for it. A failure to send it is one stderr line, `ask for review of <id> not sent: <error>`,
  and a `{"time", "change_id", "result": "review ask not sent", "error"}` row in the team log (a failure to write
  that row is dropped); it never fails or delays the publish or the zone moves (S-29 item 4).
- **`codeteam-land <m> finding <change> --zone <z> --where <w> --severity 1|2|3 --kind <kind> --what <text>
  [--belongs <where>] [--receipt <id>|none]`** files a finding (`CODETEAM_SESSION` required). A missing field, a zone that is neither one
  of the team's zones nor `orc`, `--wo`, or a `<change>` that is not a published change is refused. The finding's id
  is `<full change ID>#n`, n counting that change's findings from 1. Its record holds `id`, `time`, `by`, `also`,
  `feature` and `change_id` (both the change ID), `commit` (the published commit), `wos` (empty), `zone`, `where`,
  `severity`, `kind`, `what`, `belongs`, `state` (`open`), `fixed_by`, `closed` and `reason` (null); on a ccjin team it also holds `receipt` (the `--receipt` value: a receipt id, `none`, or null when not given), and a `Reason: code-wrong` finding without `--receipt` is refused (exit 5). Except as said below, it is routed as
  one FIX-FORWARD REQUEST to the zone's coordinator, the orchestrator for `orc` (S-29 item 2, S-9), naming the id,
  zone, change and commit, severity and kind, where and what, and the two ways out: `codeteam-land <m> squash <z>
  --fixes <id>` and `codeteam-land <m> finding-drop <id> --reason <why>`. It prints the id. A finding with `--kind
  security` has the same record; its message goes through `security_fix_forward` (below) with about `change <change
  ID> at <first 12 of commit>` and fix `codeteam-land <m> squash <z> --fixes <id>`, so the orchestrator also gets the
  SECURITY NOTE when the zone's coordinator is not the orchestrator (the routing lives in `bin/land_v55/route_finding.py`, called by `bin/land_v55/change_finding.py`). A severity 3
  finding of any other kind than `security` or `comment`, whose `--where` path (before the first `:`) is not a `.md` under
  `docs/design/` or `rules/` (`spec_doc`), goes to `daily_fix_forward` instead: it joins `fix-forward/<zone>-<day>.json` in the
  team's folder (`fix_batch`: `{"zone", "day", "fixes": [ids]}`, written under the findings lock). It sends one REQUEST to the
  coordinator, naming the record and saying the ids go up in one squash with `--fixes` for each, only when it starts the record
  (no record, or none of its ids still open: the record is reset to that id); a later one sends no message and prints
  `<id>: joins the fix-forward in <record>` on stderr. A `comment` finding (any severity) not on such a `.md` instead joins
  `fix-forward/docs-<zone>.json` (`bin/land_v55/docs_fix_forward.py`, the same `fix_batch` rule), here and in the v5.4 backlog
  review (`bin/land_v55/core/review/cmd_finding.py`, `_route_backlog_finding`). The one that starts it sends one REQUEST to
  the guard, saying what he does with that docs-only work order. Here he cuts a request folder for it (`codeteam-land <m>
  wo-cut <z> <wo>`), fixes its findings there with comment-integrity, commits them and runs `codeteam-land <m> join <wo>`;
  the zone coordinator's next squash carries it up (`codeteam-land <m> squash <z> --fixes <id>`, one `--fixes` for each id
  in the record). In the backlog review he cuts it, fixes its findings with comment-integrity and lands it
  (`codeteam-land <m> land <wo> --fixes <id>` for each id in the record). When the guard files that first finding himself,
  no REQUEST is sent and the same text goes to stderr. A later one sends no message and prints
  `<id>: joins the docs-only work order in <record>` on stderr.
  A finding on such a `.md` stays its own FIX-FORWARD REQUEST, never batched, and so does every other sev 1-2 finding
  here that is not a comment. A backlog sev 3 code finding joins the day's record as above.
- **`codeteam-land <m> finding <change> --same-as <id>`** adds the caller to the `also` of finding `<id>` on that change (unless
  the caller filed it) and sends no request, as v5.4's `--same-as` does; an `<id>` that is not one of that change's
  findings is refused. It prints `<id>: <name> agrees (no new request)`.
- **`codeteam-land <m> finding-drop <id> --reason <why>`** marks the finding `dropped` (`state`, `reason`, `closed`,
  `dropped_by`: `CODETEAM_SESSION`, else `?`), prints `<id>: dropped`, and withdraws that finding's FIX-FORWARD messages
  whose turn v2 has not run (queued, held, or delivered with the turn not yet seen) (`bin/land_v55/core/review/cmd_finding_drop.py`). `Team.notify` (`bin/land_v55/core/shared/team.py`)
  appends the output of its notify command (`codeteam2 say` prints the message ids) to `fix-forward-sent.log` in the
  tool's `land/` folder for any message whose text starts with `FIX-FORWARD ` (the finding, daily, docs, security, recheck and
  validation requests). `finding-drop` takes the ids logged on lines holding `FIX-FORWARD <id> |` and runs one `codeteam2 drop
  <m> <ids> --note "finding <id> dropped"` (the command is `[land].withdraw` when set); v2 leaves a message already delivered and
  past its turn. With no log or no ids nothing runs. A `slow#N` follow-up is dropped in `slow-tests.json` and withdraws nothing.
  Three limits: posts made before `notify` logged them are not withdrawn; a drop within seconds of a post can miss its id, since
  the `say` runs in the background; the log is never trimmed.
- **`codeteam-land <m> finding-rekind <id> --kind K [--severity N] [--zone Z]`** changes an open finding's kind (and severity and zone when given) in its findings file, appends `{from, to, by, time}` to the row's `rekinds`, removes `<id>` from `fixes` in every `fix-forward/*.json` record and routes the row again with `route_finding`. It prints `<id>: <old> -> <new>`. It refuses off `[land]` v55, on an id that is not open, on an unknown zone, and on a finding not filed on a published change (`<id> was not filed on a published change; finding-rekind takes a finding on a published change`), saving nothing (`bin/land_v55/rekind_finding.py`).
- **A recheck whose failing steps all could not run** files one finding, not one per step (`apply_recheck_findings`,
  `bin/land_v55/core/recheck/apply_recheck_findings.py`). When every non-passing step's tail holds the same `the check could
  not run: <why>` line, they count as one failing test, `compile batch (<cause>)`, opened against the first failing step's owner
  with zone `orc`, so one FIX-FORWARD REQUEST goes to the orchestrator. It says `Its check did not complete (<cause>), so this is
  no verdict on the code`, gives the `finding-drop` way out and asks for no work order. The finding stays open while any step of
  a later recheck still refuses with that cause, and closes (reason `no longer refused at M <first 10 of M>`) on a recheck where none
  does. In a recheck where other steps fail for other reasons, a step with that refusal keeps its own zone's finding, with the
  same no-work-order text (`open_recheck_finding.py`).
- **A failing compile step in a recheck, outside a move recheck,** is opened against `fix_forward_owner`'s zone for the
  folder in its `compile <zone> (<folder>)` name (`orc` when no zone holds it or two tie) or against `orc` for the compile
  batch step (`compile batch (<cause>)`), not the landed zone
  (`bin/land_v55/core/recheck/compile_step_owner.py`); the owner row still sets the finding's feature and work orders. A step
  whose landed record is None, and any other step, keeps the usual owner.
- **A skipped step never becomes a finding.** A recheck test whose result is `skipped` (step outcome `SKIPPED`: the step's command exited 8, zone-tool's
  no check to run) is passed over by `recheck_findings`: it opens, grows and closes no finding, and the compile-batch rule above does not count it as failing
  (`step_failed` is true for any outcome but `PASS` and `SKIPPED`).
- **The recheck finding's REQUEST** (`open_recheck_finding`) asks, on v5.5, for the fix in the zone's next squash
  (`codeteam-land <m> squash <zone> --fixes <finding id>`); v5.4's text, a work order landed with `land --fixes`, is unchanged.
- **Security findings (rule 12, Bob 2026-11-17).** A security finding never holds work: it is recorded with
  severity, location and owner, raised to the orchestrator, and fixed forward by an order in the owning zone.
  Findings of other kinds hold.
  - **`bin/land_v55/security_fix_forward.py` `security_fix_forward(team, finding, about, fix)`** sends one REQUEST
    to the owning zone's coordinator (the orchestrator for `orc`): `FIX-FORWARD <id> | zone <z> | <about> | sev <s>
    security | <where>: <what> | from <by>. A security finding holds nothing (rule 12): open a fix-forward work
    order; it goes up with <fix>. Not real: codeteam-land <m> finding-drop <id> --reason <why>.` When that
    coordinator is not the orchestrator, it also sends the orchestrator one NOTE: `SECURITY <id> | zone <z> |
    <about> | sev <s> | <where>: <what> | from <by>. Recorded open and sent to <coord> as a fix-forward; it holds no
    work.`
  - **v5.4 Stage 3 (`codeteam-land <m> reviewed`).** A finding filed with `--kind security` holds nothing: at the
    reviewer's `reviewed` it is sent through `security_fix_forward` (fix: `codeteam-land <m> land <wo> --fixes
    <id>`) and stays open. The verdict is findings (sent back, nothing lands) only when a finding of another kind was
    filed, and then only those others are sent back; with only security findings the verdict is pass and the work
    order lands. The same holds for `--with` set partners. Accepting a Stage 3 review never closes a security
    finding: it stays open until a work order landed with `--fixes <id>` closes it. An open security finding never
    causes the "nothing committed since findings" refusal on the next land. A security finding filed after landing
    (feature review, backlog) is sent through `security_fix_forward` too.
  - **`send-back` is not for a security finding.** Kong files one after publish with `codeteam-land <m> finding
    <change> --kind security`, where it holds nothing. `send-back` leaves out findings tagged `Kind: security`,
    as it does `Kind: comment`, and prints where each was left out and how to file it after publish. If no
    findings remain, it refuses with exit 5 without recording a send-back, dropping approval or notifying the zone.
    Other findings are sent back and hold the change until Kong approves again. `send-back` takes no landing lock: under the approvals lock (`approvals_lock`) it refuses (exit 5, nothing recorded) a change whose commit is already on the base branch (`commit_on_base`), else writes the round, then drops the approval. It waits at most for G8's approvals window, from G8's second review read until base has moved, so a send-back before that read takes the change out of its batch. `approve`, `land-change`, `land-verdict` and `publish` do not stop on an open finding, so
    none holds on a security finding.
  - **`codeteam-land <m> sent-back-drop <change> --reason <why>`** ([land] v55) marks the latest round of
    `land/sent-back/<change>.json` dropped, for a send-back filed in error: it sets the record's `dropped` to `{by, reason,
    time}` (`by` is `$CODETEAM_SESSION`, `?` when unset; `time` is now) and writes the record back whole, its earlier rounds
    and every other field unchanged, and prints `sent-back <change>: latest round dropped`. `<change>` is the file's name as
    given, so it is the full change ID; it is not resolved from a prefix. It runs under the landing lock and, inside it, the
    approvals lock, the lock `send-back` writes its round under. `findings --open` stops listing the round; `findings-count`, `show --since-approval` (which still reads its
    commit) and G8's recheck still see it, and the recheck still holds a landing member at that commit until Kong approves
    again, since the approval `send-back` removed is not restored. Refused (exit 5, nothing written; messages on stderr):
    `sent-back-drop needs [land] v55` on a team without [land] v55; `sent-back-drop <change>: no sent-back record at
    <path>` when the file is missing or is not a sent-back record; `sent-back-drop <change>: its latest round is already
    dropped`. `--reason` is required and may not be empty or blank: the argument parser refuses it with exit 2. A later `send-back` of the change keeps the
    dropped round, still marked dropped, under `earlier`; its new round is open (`bin/land_v55/cmd_sent_back_drop.py`,
    `cmd_send_back.py`, `sent_back_open.py`).
  - **Publication and security findings.** G8 moves the team's base and, when `heads_remote` is configured, pushes that base to the remote; the remote may be public. This push does not gate on open security findings. The public gate, when one is built, reads the open security findings in `land/findings/<change>.json` and `land/findings/<wo>.json`.
- **Tool findings (tatertot 2.3 and 2.5; S-55).** This entry applies on v5.4 and v5.5 alike.
  - **`bin/land_v55/record_tool_findings.py` `record_tool_findings(team, report, wo, rules) -> list[str]`**, bound into
    `bin/codeteam-land` by `bin/land_v55/__init__.py` `FILES`, records the errors in one Tao report as
    findings on work order `<wo>`. `report` is the JSON of `cctao check --json` (its stdout;
    `report_at_top` makes the paths relative to the top when the rule file is in a subfolder (for `cctao` only);
    Tao's contract:
    team-temperare Orc-Temperare `ledger/reports/stage2-handoff-2026-11-17.md`). The caller, the check command `tool-check` (the
    next entry), hands it the report of every `cctao` run that exits 1, 4 or 6; exit 1's report also holds any
    security errors. `rules` is the rule file `cctao` ran with, a path relative to the repository top. The caller hands
    each finding's `path` relative to the top (`tool-check`'s `report_at_top` for `cctao`; `check_command`'s paths are used
    as given); the recorder uses it as given.
  - Only a finding with severity exactly `error` is recorded; warnings and every other severity are not.
  - **`bin/land_v55/append_findings.py` `append_findings(team, f, build) -> list[dict]`**, bound into
    `codeteam-land`: under the findings lock (`FindingsLock`) it loads `land/findings/<f>.json` (`load_findings`),
    calls `build` once with a copy of the loaded rows, and when `build` returns rows saves the loaded rows followed by
    them, in order (`save_findings`), and returns them. `build` runs under the lock, so ids numbered from the rows it
    is handed (`<f>#<n>`) are unique. A raise from loading or from `build` propagates with nothing saved; no rows, no
    write. `record_tool_findings` and `change_finding` file their rows through it. A caller outside `codeteam-land`
    can reach it by loading `bin/codeteam-land` as a module and calling
    `append_findings(Team(<manifest>, create=False), <wo>, build)`.
  - **The store.** The reviewers' findings file `land/findings/<wo>.json`, written under the findings lock only when a
    row is new. The id is
    `<wo>#n`, counting on from the rows already there. A record holds `id`, `time`, `by` (`cctao`), `also` (`[]`),
    `feature` (the work order), `wos` (`[<wo>]`), `zone`, `where` (`<path>:<line>`, or the path alone when the
    finding's `line` is null, as for dependency findings), `line` (the finding's int, or null; null on rule-file
    rows), `severity` (2), `kind` (`cctao`'s
    kind), `what` (`Reason: <rule id> <cctao's what>`), `belongs` (null), `fixed_by` (null), `state`, `closed` and
    `reason`. `zone` is the path's fix-forward owner (`bin/land_v55/fix_forward_owner.py`: the one zone whose longest owned
    entry holds it, `.` counting least, so a path only one zone's `.` holds stays that zone's; `orc` when none does; `orc` on a tie).
  - **Severity 2.** On the 1|2|3 scale a 1 is a reviewer's "exploitable now, or secrets exposed" (perkins-land), which
    a rule hit cannot judge.
  - **Dedupe.** A finding is not recorded again when that file already holds a row by `cctao` with the same `what`
    and the same path, from an earlier call or earlier in the same report. A row's path is its `where` itself when
    its `line` is null, and its `where` without `:<line>` when `line` is an int; a row with no `line` key (written
    before the field existed, by a recorder that refused a null line, so its `where` is `<path>:<int>`) has its
    `where` without one trailing `:<digits>`, or the whole `where` when there is none. Such a row cannot show whether
    a path ending in `:<digits>` had a line; it is read as lined. A row that has the key never has a digit suffix of
    its path read, so path `a:3` with a null line and path `a` on line 3 are two rows. The same rule, path and
    message on the same work order count once; the line does not count. A deduped finding sends nothing again.
  - **Kind `security`.** `state` `open`, `closed` and `reason` null. After the lock is released it is raised through
    `security_fix_forward` with about `work orders <wo>` and fix `codeteam-land <m> squash <zone> --fixes <id>` under
    `[land] v55`, else `codeteam-land <m> land <wo> --fixes <id>`: one FIX-FORWARD REQUEST to the zone's coordinator,
    and a SECURITY NOTE to the orchestrator when that coordinator is not the orchestrator. The orchestrator recipient is `seat_recipient(team.m, "orc")`, not `[land] orchestrator`; when the coordinator is that recipient, it gets the REQUEST alone and no SECURITY NOTE. It holds nothing (rule 12).
  - **Any other kind (such as quality).** `state` `warned`, `closed` its time, `reason` `a rule finding: it warns and is counted, never refuses`. No message is sent.
  - **Rules that cover nothing (`cctao`'s 6).** Each entry of the report's `covers_nothing` (a repository rule whose paths
    match no file) is recorded after the error findings, in list order, as an open row against the rule file `rules`: kind
    `rule-file`, `where` `rules`, `line` null, `what` `Reason: <rule> covers nothing`, severity 2, `wos` `[]`, `feature`
    the work order, `state` `open`, `closed` and `reason` null, `zone` the fix-forward owner of `rules` (as above;
    `orc` when none). It is a fix-forward on the rule file: with no `wos` it holds no work order and does not count against
    first-time; no message is sent; it is deduped as any row; a fix lands with `--fixes <id>`. An absent or null
    `covers_nothing` lists none. The shape is confirmed by Tao: entries `{rule, engine}`, the key always
    present, `[]` for none; `tool-check` reads only `rule`, and a report in another shape fails closed (the check could
    not run).
  - It returns the ids it recorded: the error findings' in report order, then the `covers_nothing` rows'.
  - **Errors.** `ValueError`, with nothing written and nothing sent, when the report is not JSON, is not an object, its
    `findings` is not a list, a finding is not an object, or an error finding lacks a str `rule`, `kind`, `path` or
    `what`, or its `line` (the key must be present) is neither an int (a bool is not one) nor null; also when
    `covers_nothing` is neither absent nor null (no rules) nor a list of objects each with a str `rule`.
  - **Readers.** `findings-count` counts these rows with the reviewers' (by their kind, `security` or any other, raiser
    `cctao`, Reason the rule id); `findings` lists them; first-time (`cmd_first_time`) counts a refused or open
    tool row on a work order, within its days, like any finding not dropped, so that work order is not first-time right.
    First-time and the Stage 3 hold read `wos`, so a `rule-file` row (`wos` `[]`) counts for neither.
- **Check command (tatertot 2.1; S-54).**
  - **`codeteam-land <m> layout [--all]`** checks tracked base files against the base layout and prints `drift: <path>: <reason>` for paths outside it or under an output glob. It also prints `drift: <lane>: <entry>: no place in the layout` for an `owns`, `orchestrator_owns` or `lane_shared` entry with no place. `--all` adds untracked, non-ignored files in lane worktrees under `<root>/zwt`, as `drift: <zone>: <path>: <reason>`; a lane whose HEAD has no layout uses the base's. A clean check prints `layout: no drift` and exits 0; drift or invalid layout exits 1. With no base layout it prints `layout: no layout declared` and exits 0.
  - **`codeteam-land <m> tool-check [--wo <key>] [<path>...]`** (`bin/land_v55/cmd_tool_check.py`, with
    `cctao_check_run.py`, `check_command_run.py`, `tool_check_key.py`, `tool_check_base.py`, `report_at_top.py`, `json_or_none.py`, `missing_root_files.py` and `print_tool_findings.py`) is the check a
    team's `ZONE_CHECK_CMD` calls after
    `make --no-print-directory check`, for example `make --no-print-directory check && codeteam-land <m> tool-check`;
    zone-tool hands it the slot's paths. It finds the git top level of the current folder
    (`git rev-parse --show-toplevel`). First it prints the `[land] root_files` the repo has and the top lacks
    (`missing_root_files`, which `codeteam-land zit` also uses; globs are expanded on the repo's disk) as
    `tool-check: <top> lacks <files> that the repo has`, and the check goes on. Then, when no `check_command` is set, a rule
    file `<rules>` missing at the top means the check could not run. It then runs `cctao check --json --rules <rules> --base <base> <paths relative to the top>`
    there, with no time limit. It looks for `cctao` on `PATH`, then at `~/.local/bin/cctao` (searched only when a home is known). With no paths it checks the whole tree.
    When `[land] check_command` (a non-empty list of strings) is set, that argv runs in the top instead of `cctao`, with each
    `{base}` replaced by `<base>` and no paths, with no time limit either; its exit
    codes, JSON report and stderr are read as `cctao`'s.
  - **Layout.** Before running the configured check, tool-check checks the request's whole diff: added paths, including a move's new path, must be inside the layout and outside output globs. Each refusal prints `layout: <path> <reason>`, followed by `tool-check: REFUSED: the layout check failed`. An invalid layout is refused with `layout: layout.toml at <rev> is not valid: <error>`; with no layout declared, nothing is checked.
  - **Exits.** The tool-check exits 0 on a valid check, 1 for a layout refusal, 5 when `cctao` (or `check_command`) exits 5, and 2 when the check could not run for another cause. `cctao`'s 0 passes
    (`tool-check: clean`). `cctao`'s 4 (only security errors kept): the findings are recorded with `record_tool_findings`
    and it passes. A valid `cctao` exit 1 with non-security rule errors also passes: findings are recorded, with rule findings warned and closed. Exit 1 without such a finding, or a report contradicting its exit, means the check could not run.
    `cctao`'s 6 (a repository rule covers nothing; `cctao`'s precedence is 1, 5, 3, 4, 6, 0) is recorded and passes like 4,
    provided the report's `covers_nothing` is a non-empty list and it holds no quality `error` finding (1 ranks above
    6, so such a report contradicts itself); otherwise that 6 could not run. A security `error` finding on a 6 is
    recorded and printed, and the run passes (rule 12).
  - **Could not run (never clean; exit 5 when `cctao` exited 5, else exit 2):** `cctao` exits 2, 3, 5 or any code other than 0, 1, 4 and 6; `cctao` is in neither `PATH` nor `~/.local/bin` (the message is `cctao is not on PATH nor in <home>/.local/bin`, or `cctao is not on PATH nor in ~/.local/bin (not searched: no home known)` when no home is known), or
    fails to start; `cctao` is to run (no `check_command` is set) and the rule file `<rules>` is not at the top (the message is `<rules> missing at the repository top`); `check_command` is not a non-empty list of strings, or its run fails to start; the git top level cannot be found; stdout is not a JSON object whose `exit` is an int (a bool is
    not one) equal to `cctao`'s code; a 6 whose `covers_nothing` is absent, null or empty, or whose report holds a quality `error`
    finding; or finding the base fails (`git merge-base` fails or cannot start), or finding the key or
    recording raises any exception, the recorder's `ValueError` included. In the cases before the record call nothing
    is recorded.
  - **The rule file and the base.** `<rules>` is `[land] check_rules` (default `tao.toml`), a path relative to the
    top. `<base>` limits the findings to lines added since it. For a request folder with a zone, it is `git merge-base HEAD zone/<zone>`, without a stored `zone_boundary` fallback; otherwise, in the integration folder, it is the waiting landing record's `base`. Else it is `git merge-base HEAD` against the team's base on v5.5 or integration on v5.4. `cctao` reads only the files
    under the rule file's folder and reports paths relative to it; on `cctao`'s run `tool-check` makes each finding's path
    relative to the top (`report_at_top`) before it records and prints; `check_command`'s paths are used as given.
  - **Output** (stdout): on `cctao`'s 1, 4 or 6, each `error` finding in report order as
    `<path>:<line> Reason: <rule> <what> (<kind>)`, or `<path> Reason: ...` when its line is null; then each
    `covers_nothing` entry as `<rules> Reason: <rule> covers nothing (rule-file)`; then the verdict line
    `tool-check: passes with security findings only (recorded: <IDs or none new>)`, `tool-check: passes; rule findings warn (recorded: <IDs or none new>)` or, on 6, `tool-check: passes with rules that cover nothing
    (recorded: <IDs or none new>)`. When the check could not run, the last 12 lines of the check's stdout, then the last 12 lines of its stderr (when the check ran), each indented two spaces, then
    `tool-check: REFUSED: the check could not run: <why>`.
  - **The key** the findings are recorded on (`land/findings/<key>.json`): `--wo` when given and non-empty; else the
    work order whose `land/wo` record's tree is the top level; else, in the team's integration folder with a landing
    waiting for a verdict, the first member's change ID (the change itself for one squash); else the top folder's
    name. Each row's `zone` is still its path's fix-forward owner (as above), so the FIX-FORWARD goes to that zone's coordinator.
  - On v5.2-flow teams Stage 5's recheck already runs `compile_steps` on M, so the slot runs there with no change.
- **`codeteam-land <m> findings [<change>] [--open] [--zone <z>] [--json]`** lists findings as v5.4 does. A named
  key resolves to its full change ID by prefix; a key that matches no published change is used as given (so
  `findings validation` still works). A finding with a change ID prints `change <first 12 of the change ID>` where a
  v5.4 one prints its work orders. In human-readable finding lines, stored `G7` in `by`, `also`, or `where` is
  displayed as `combined integration tests`; JSON retains the stored values.
- **`codeteam-land <m> findings-count [--zone <z>] [--until <time>] [--json]`** counts, on demand, every finding in
  `land/findings/*.json` (any state) and every finding of every round in the well-formed
  `land/sent-back/<change_id>.json` records (approved since or not), and findings in well-formed change review rows in
  `reviews/*.jsonl`. `send-back` keeps every round in that file: the
  top-level fields are the latest round, and an optional `earlier` list holds the prior rounds oldest first, each
  `{commit_id, zone, findings, time, previous_approval}`, plus `dropped` when that round was dropped; a file without `earlier` is one round. It refuses (exit 5,
  naming the file, nothing written, approval kept) when the existing file is not a sent-back record. One file is read
  by `bin/land_v55/sent_back_record.py` (None when unreadable, not JSON or malformed, a malformed `earlier`
  included), its rounds by `sent_back_records.py`, which `sent_back_open` reads through: `findings` lists a round's
  findings until an approval of the round's zone (published or not, or an old-form one of its change) is at or after
  that round's time, a later round's non-null `previous_approval` counting as one. A round carrying a `dropped` entry is not listed; its `previous_approval` still closes the earlier rounds. It
  prints four lines: `findings <total>: land/findings <n>, sent-back <m>, change review <k>`,
  `by kind: ...`, `by Reason: ...` and `by raiser: ...`, each `<name> <count>` ordered by count descending, then name.
  The human-readable raiser label maps stored `G7` to `combined integration tests`; `--json` retains `G7`. Kind and raiser are a findings record's `kind` and `by` (`also` is not counted); a sent-back finding counts as kind
  `(none)` and raiser Kong. The rows `record_tool_findings` files are counted with the rest, raiser `cctao`.
  Reason is the first `Reason: <tag>` in the finding's `what`, the tag a leading letter followed by letters, digits,
  `_` and `-` (so a rule id such as `secret2_x` counts whole); `(none)` when there is none.
  `--zone` keeps one zone's; `--until` keeps records dated at or before an ISO 8601 time (no offset is local time; one
  that does not parse is refused); a sent-back round is filtered by its own zone and time. No findings prints `no findings`; `--json` prints `{"total", "findings",
  "sent_back", "kind", "reason", "by"}`. It writes nothing (no cache, index or lock) and loads the team without
  creating `land/queue`, `reviews` or `wo`. It reproduces the objective's tatertot baseline method (objective 1.2)
  (`bin/land_v55/cmd_findings_count.py`, `finding_counts.py`).
- **`codeteam-land <m> backfill-wos --since <time> [--dry-run]`** (`bin/land_v55/cmd_backfill_wos.py`) fills `wos` into each
  `v55-published.jsonl` row published at or after `<time>` that lacks it; prints `<line> <zone> <change_id> <wos JSON>`
  per row; with `--dry-run` the record is not written; otherwise it runs under the landing lock, refuses while a landing
  waits, and replaces the record in one step.
- **`codeteam-land <m> reviewed <change>`** marks the review of that publish done: only a name in `owners(team)` may
  (`CODETEAM_SESSION` required). It appends `{"time", "change_id", "by"}` to `land/v55-reviewed.jsonl` and prints
  `<change ID>: reviewed by <name>`.
- **`codeteam-land <m> layers --change <change> [--json]`** lists the layer violations new at the published commit:
  those found at it and not at its parent (keyed on from, to and the manifest path without its line). The text line
  names `<commit> (new since <commit[:10]>^, change <change ID>)`; `--json`'s `ref` is the commit. It reads the
  dependency manifests (Package.swift, Cargo.toml) only at the change's commit and its parent, never the landing ref,
  and wins over `--ref` and `--feature`. The `[layers] order`
  is read from the team manifest at the commit (and the parent's from the manifest at the parent), by the manifest's
  path relative to the repo. Outside the repo, the manifest on disk is used; in the repo but absent at the commit or
  the parent, that side has no order and no violations (so with the parent missing, every violation at the commit is
  new; with the commit missing, it prints `no [layers] order in <manifest> at <commit>: nothing to check`)
  (`bin/land_v55/manifest_at.py`). With no order at the commit, `--json` prints that same text line, as every no-order
  case does. `--feature` is unchanged.
- **`codeteam-land <m> layers`** without `--ref` checks `integration` under `[land] v55` (where land-change lands on
  integration and there is no landing branch), and `landing` otherwise.
- **`codeteam-land <m> squash <zone> [--fixes <id>]... [-m <message>]`** names the findings the squash fixes
  (`--fixes` repeats). Each id must be an open finding, checked before the ZIT lock is taken; one that is not exits 1 with
  `squash <zone> --fixes <id>: no open finding <id> (see findings --open)`. A `slow#N` id must instead be an open
  slow-tests follow-up in `land/slow-tests.json` (the zit slow flag below); one that is not exits 1 with
  `squash <zone> --fixes <id>: no open slow-tests follow-up <id> (<path to slow-tests.json>)`. The ids are recorded in
  `land/v55-fixes.json`, keyed by the squash's change ID, in order and without duplicates, after any ids a withdraw held
  under the key `zone/<zone>` (the withdraw bullet below), which move onto this squash's entry and leave that key; a rework keeps the change
  ID, so it keeps them. Inside the ZIT lock, before making the squash, added paths and move destinations are checked against the zone's layout; a refusal prints the layout reasons and `squash <zone>: REFUSED: the layout check failed`, then exits 1.
  The squash's message, or a rework's `-m` message, carries the `Doc-Level:` lines of the commits it replaces
  (`origin..zone/<zone>`, which on a rework is the squash out and the work since it, read once under the ZIT lock):
  after a blank line, one line per document the squash changes (`squash_paths`; the general line without a path counts as one document), at the highest
  level (`patch` < `minor` < `major`) over those commits and the message together, skipping a line the message already
  states (`with_doc_levels`, called by `cmd_squash`); a line for a document one commit changed and a later one restored is left out. A rework without `-m` passes no message and adds no line (ccwuji remakes the squash from its caller text). On v5.4 the docs pass reads the squash's description and
  the landing's own `--doc-level`, not the replaced commits; on v5.5 `land --doc-level` still records a level for its work order and `stated_levels` reads it together with the `Doc-Level` lines of
  the squash's own commits (the highest wins; with none the level is patch, or hand when the version was changed by hand), so a replaced commit's line would otherwise be lost.
  For a published row without a recorded landed commit, the docs pass finds the land merge on the target's first-parent history by change ID and zone. It reads subjects `land <change> (<zone>)` and `land <change> (<zone>/rwt-<request>)`. The changelog entry is the squash's subject, from the land merge's second parent or the landed commit itself when it is not a merge. `accept-positions` recognizes the same land merge forms and the squash at their second parent, as well as Wuji trailers.
  A squash leaves the zone where it is and does not wait for request folders open on the zone's work
  (`codeteam_jj.squash`). stdout is `squash <change> <commit>`, or `rework <change> <commit>` for a rework; exit 1 when ccwuji
  refuses the squash or rework (a conflicted one among them: none is made), and 2 for a zone a landing set holds (`zone_set`),
  before anything is made. A squash or rework that returns first widens the zone folder, best effort,
  to the zone's folder paths at the new commit under the ZIT lock it
  already holds (`widen_zone_folder`).
- **The close.** When that squash is published, its entry in `land/v55-fixes.json` is read, and each id still
  open gets `state` `closed`, `fixed_by` the change ID and `closed` the time; the publish prints
  `closed <id> (fixed by <change ID>)` for each (S-29 item 3). Its `slow#N` ids are closed through
  `close_slow_followups`, with `closed_by` the change ID and a NOTE to the team's designer, and each one closed is
  printed `closed slow#N (fixed by <change ID>)` after the findings. The entry stays in `land/v55-fixes.json` until
  every close in it has succeeded; only then are the ids it held removed (ids recorded for the change since stay), so
  a failed close leaves its ids recorded. After its own entry, every publish retries each leftover entry of another
  change already published (its change ID has a row in `land/v55-published.jsonl`), in the file's order, through
  `close_fixes`, printing `closed <id> (fixed by <that change ID>)` for each id closed; the map is read under the
  findings lock, released before any close, and entries of changes squashed but not yet published are left alone. A
  retry that fails is one stderr line, `findings fixed by <change ID> not closed: <error>`, and its entry stays for
  the next publish to retry. An error reading or writing the records is one stderr line, and the publish goes on.
  Exit codes are unchanged.
- **The withdraw.** `codeteam-land <m> squash-withdraw <zone>` holds the withdrawn squash's entry in
  `land/v55-fixes.json` under the key `zone/<zone>`, after any ids already held there, once each, since the withdrawn work stays on the zone
  (`drop_fixes` in `bin/land_v55/drop_fixes.py`, under the findings lock, inside the withdraw's ZIT
  lock; no file or no entry: no write). The zone's next squash carries the held ids onto its own change ID ahead of its own `--fixes`
  (`record_fixes` in `bin/land_v55/record_fixes.py`), so the findings and slow-tests follow-ups the withdrawn squash named stay open until that squash is
  published; the held key is never closed by itself, since a publish's leftover pass reads only keys a row of `land/v55-published.jsonl` names. An error
  reading or writing the record is one stderr line, `squash-withdraw <zone>: <change ID> withdrawn, but its fixes entry
  was not carried to the zone's next squash: <error>`, and the withdraw stands with its exit unchanged.
- **The after-publish NOTE** for each zone goes to that zone's coordinator as `zone_coordinator` names it (the
  orchestrator for `orc`, S-9), not to `Coord-<zone>`. The NOTE goes to every zone `reach` names for the landing's
  changed list from the recorded base, by path reach over that list alone (`bin/land_v55/publish_landing.py`; it never follows the
  `[land] test_owners` map): the reach G7 uses when `g7_owner_zones` gives None, without G7's code-read view join (the zones that hold a changed file and every zone whose
  package depends on one by path, or that names it in `deps`; by path a changed test file that a zone owns reaches
  every zone tied at the longest owned entry, and a changed file that matches a `[land.contracts]` pattern also reaches that pattern's
  consumers), except the publishing zone. A failure of `reach` is one stderr line, `publish NOTEs not sent: <error>`,
  and the publish goes on.
- **The validation finding's REQUEST** (`open_validation_finding`) asks, on v5.5, for the fix in the zone's next squash (`codeteam-land <m> squash <zone> --fixes <fid>`) instead of a work order landed with `land --fixes`; v5.4's text is unchanged. It is opened for real failures only: load failures are sorted out first.
- **Validation load failures (SPEC v5.5 Stage 7 steps 1, 4, 5, creator #7311).** One path serves v5.4 and v5.5
  (`validate_one`, `run_validation_tick`, `due_validation` and `stage6_passed` in `bin/land_v55/core/validation/`;
  the rest one file each under `bin/land_v55/`). When a run's result is fail or hung, `validate_one` hands the row to
  `sort_failures(team, a, C, row)` before the row is written; each failed or hung test except `suite` is sorted:
  - **Rule 1, history.** `load_history` finds the newest validated commit P at which the test passed (skipped runs and
    runs that could not run passed over; a run that does not list the test counts by its own result); `changed_since`
    lists the files changed P..C (`git diff --name-only --no-renames`, so a rename counts both paths; none when git
    cannot say, which leaves the test to rule 2); when none of them is in the test's Stage 2 reach (`touches_test`: a
    folder step `<group> tests (<folder>)` by `reaching_tests` alone; any other name by `reach` of its zone, orc
    reached by any change), the test is a load failure.
  - **Rule 2, one rerun.** Otherwise `rerun_alone` runs the test once more, alone, after the suite, through `check_at`
    with its own `suite` and `log` (`<C>.rerun-<8 hex>`): a steps tier as its tier suite with `--only <name>` (today a
    folder step), another tier through its `rerun` command (`{test}` is the name, shell-quoted). pass: a load failure. fail or
    hung: a real failure. No way to rerun, or any other result: a real failure.
  - A load failure gets test result `load` and `load_rule` 1 or 2, files nothing and sends nothing, except rule 4's
    one request; it gets one line in `land/load-failures.jsonl` (`LOAD_FAILURES_FILE`; `append_load_log`, read by
    `load_log_rows`). A real failure is filed as before (`apply_validation_findings` gets only the tests whose result
    is not `load`; an open finding for a load-failed test is left as it is), and `bisect_blame` gets the sorted row.
  - **Rule 3, never a hold.** A fail or hung row whose only failures are load failures becomes result `pass` with
    `counted_as_passed`, and `stage6_passed` takes a `load` test as passing, so a load failure alone never holds a promote; an open finding
    filed for that test earlier still refuses a v5.4 promote (`promote_validated` -> `stage7` -> `check_promotion`,
    through `unfixed_failures`) until it closes.
  - **Rule 4.** A test's third load failure sends its owning zone (`validation_zone`; to `zone_coordinator`) one
    REQUEST, `LOAD-FAILURE <name> | zone <zone> | ...`, asking it to remove the test's dependence on time
    (`load_fix_request`). It is the only one ever for that test; later load failures go to the log only.
  - **Rule 5, no run.** `run_validation_tick`, before the Stage 6 admission, starts no run at C when every file
    changed since the last passing run P is neither product code (not a `docs_only_suffixes` document, not a test
    file by `test_globs`) nor a validation test (`folder_kind` `validation`, or under `[land] validation_tests`,
    default `tests/validation`) (`unchanged_since_pass`); `due_validation` lets such a commit past a reserved host.
    `skip_validation` appends `{time, commit, result: "pass", seconds: 0, tests: [], skipped: true, last_pass}` (plus
    `v54` off the lab) to `validation-results.jsonl` and a `skipped run` log line; the skipped row is a passing row for the promote
    under v5.4 (`promote_validated` -> `stage7` -> `check_promotion`); under v5.5 no promote runs, and G8's
    `publish_landing` calls no validation check.
  - **The log.** One JSON object per line, each with `time`, `kind`, `rule`, `reason` (a sentence naming the rule and
    citing validation run step N, creator #7311) and `commit`. Kinds: `load failure` (+ `test`, `zone`,
    `run_seconds`, `test_seconds`, `load_average`, `passed_at` (rule 1; null for rule 2), `load_failures`, the count
    so far); `real failure` (+ `test`, `zone`); `fix request` (+ `test`, `zone`, `load_failures`); `run counted as
    passed` (+ `tests`); `skipped run` (+ `last_pass`). `load_average` is the tier machine's one-minute load
    (`os.getloadavg` on a local tier, `sysctl -n vm.loadavg` over ssh on a mac tier, `cat /proc/loadavg` over ssh through
    `tier_host` on a wsl tier), null when it cannot be read.
- **A validation tier with a shell (`shell = "wsl"`; `tier_host`, `bin/land_v55/core/validation/tier_host.py`).** The tier's
  settings (`[land.alphallm]`) may set `shell = "wsl"` and `distro` (default `Ubuntu-24.04`). Every host step then
  runs inside the distro: `ssh` sends the command on stdin to `wsl.exe -d <distro> -- bash -l -s`, and `check_at`
  pushes with `--receive-pack="wsl.exe -d <distro> -- git-receive-pack"`. `disk_check` records `{"skipped": "wsl tier: no
  free-space measure"}`. An unknown `shell` value, or a `shell` key on a local tier, refuses where `alpha_cfg` reads
  the tier (`tier_host` dies with a message naming the tier); with no `shell` key nothing changes. The tier's
  `toolchain_fp` key pins its toolchain fingerprint, which `toolchain_fp(a)` returns for a wsl tier in place of the one
  hashed on this Mac, and which land-check compares with the one it computes on the tier. `check_at` for a wsl tier
  with no `toolchain_fp` returns result `toolchain` before the push, with detail `wsl tier <host>: no toolchain_fp
  pinned; pin toolchain_fp = "<fp>" in its settings`, `<fp>` probed from the tier's clone (`probed_toolchain_fp`: 16 hex
  characters, hashed over ssh with the PATH and pipeline of `REMOTE_CHECK`); when the probe fails the detail says the
  fingerprint could not be probed. A mac tier and `REMOTE_CHECK` are unchanged.
- **The validation finding's owner** (`validation_zone`, bin/codeteam-land): after its fixed rules (a name that is a
  zone, `tests <zone> (<dir>)` -> that zone, the suite, the validation folder and the repo folder steps
  `integration tests (<folder>)` and `validation tests (<folder>)` -> `orc`), an optional `[land] test_owners` names a repo-relative JSON file
  of shape `{"lanes": {"<zone>": ["<test name>", ...]}}` (aimodel: `tests/lanes.json`); when it is set and a zone of
  the team lists the failing test's name, or for a dotted module name its last dot-separated part (`tests.test_x`
  matches `test_x`; `bin/land_v55/mapped_test_owner.py`), that zone owns the finding (two or more such zones: `orc`), before
  the path lookup. A missing, unreadable or malformed file is one stderr line and the path lookup decides. The path
  lookup (`bin/land_v55/path_owner.py`) takes the zone with the most specific owned entry holding the test's path
  ("." counts least, globs match as the guard matches them); when two or more zones own it equally it goes to the
  orchestrator (`orc`), never the first match, and no owner is `orc` too. A name is read as a dotted Python module name
  too (`pkg.mod.test_x` as `pkg/mod/test_x.py`) only when every dot-separated part is a Python identifier and the
  last part is not a file extension (`py`, `ts`, `tsx`, `js`, `mjs`, `swift`, `rs`, `sh` and the like;
  `bin/land_v55/is_module_name.py`); the most specific entry holding either form decides. Any other name (a path,
  or a file like `check.test.ts`, which keeps the zone whose glob matches it) is read as given (Orc ruling #6998).
  Under `[land] v55` a batch's validation failure goes to the zone of the squash that land's bisect names
  (`bisect_blame`, `bin/land_v55/bisect_blame.py`; the answer is built by `bin/land_v55/bisect_answer.py` and applied in
  `bin/land_v55/core/validation/open_validation_finding.py`, which keeps the `bisect` record on the finding). When the
  bisect cannot split the batch (several squashes landed at the breaking commit, or it is undecided and several
  squashes share the failing commit), the finding goes to `validation_zone`, the lookup above, with every member named in
  its text. With no bisect answer, a failure at a commit one squash alone published goes to that squash's zone
  (`published_zone`), and a batch's commit falls to `validation_zone`.
  The bisect searches published candidates after the last row holding the last pass P, through the failed commit C. If no published row holds P, it probes no candidates and returns an undecided answer. A probe is good only on pass, and bad only when its result matches C's fail or hang and it names every target failure; a bare suite on both sides does not identify a failure. A different failure or an unusable validation result stops the search without blame, including an unrelated Jin 2 failure. At P, a fail or hang naming none of the target or only a bare suite, or a run that could not validate, gives no base answer. If all probes before C pass, C is named without a confirm probe; an earlier suspect is confirmed except under Jin 2.
  G7 reads the same map to pick its zones (see G7's commands).
- **The zit slow flag (G4; R-35 item 1, production D463).** `codeteam-land <m> zit <zone>` (`zit_passes`) hands each
  step result to `bin/land_v55/zit_slow_tests.py` `zit_slow_tests(team, folder, zone, results)`, which flags the
  steps when their run time totals over 900 s. Each record a step's `zone-test: ... ; record <path>` line names gives a row
  (`record_row`): its start (the record's `time`), its end (start plus `seconds`) and, when `build_seconds` is a number, its
  build. `slow_tests_flag` measures the union of the rows' run intervals less each build, so steps side by side count once. A
  record that cannot be read, or whose time is before the second the step started in, is not the step's run. A step with none
  keeps its own row (zone-tool's `ran` when the step reports it, else its seconds less build-queue wait; `step_run_seconds`).
  The step's build-queue wait rides on its first row as `queued_s`. It logs
  `{"time", "zit": "zone/<zone>", "commit", "slow_tests": <flag>}` to `land/landed.log`, opens or finds the zone's
  follow-up `slow#N` in `land/slow-tests.json` (none is opened within `REPEAT_HOURS` of a closed one on the same slowest step), sends the zone's coordinator, when one is opened, a REQUEST (`slow_squash_request`) that
  asks for the fix in the zone's next squash, closed by `codeteam-land <m> squash <zone> --fixes <id>`, and sends
  the orchestrator a `SLOW TESTS zit zone/<zone>: zone integration tests ran ...` NOTE. It never holds: the zit still passes or
  fails on its tests. `report_slow_tests` takes a keyword `request` (default `slow_followup_request`) for the
  REQUEST text.
- **G7's commands (R-39).** `codeteam-land <m> land-change` lists the landing's files with
  `bin/land_v55/landing_list.py`: the changed files plus the CodeGraph blast dependents that are not test files
  (production's `is_test_file` with `[land] test_globs`); by path a changed test file reaches every zone tied at the longest owned entry, and a
  changed file that matches a `[land.contracts]` pattern also reaches that pattern's consumers.
  `bin/land_v55/g7_commands.py` `g7_commands(team, folder, base, paths)` returns first the check slot's step for the
  landing's zones (S-54; the zones that depend on them, Orc's g7-dependent-zones, moot fact b2ba0f61; SPEC v5.5 §8 step 3 does not name the check slot):
  `g7_check_step` (`bin/land_v55/g7_check_step.py`), one `codeteam-land <manifest> combined-tests-check <zone>=<folder> ...` step
  over the distinct folders of those zones (one step per folder when `ZONE_CHECK_CMD` is empty, since `make check`
  alone takes no folders), labelled `compile <zone>, ... (<folder>, ...)`, run with `ZONE_CHECK=1` and the manifest's
  `ZONE_CHECK_CMD` (`check_slot_command`) pinned in front of it; none when the team has no `make check` and no `ZONE_CHECK_CMD`, and
  `g7_commands` adds none when `[land] check` is `""`. When the zones are `g7_owner_zones`' (not None), the check slot gets them joined with `reach`
  from base over the changed paths that are not documents (`docs_only_suffixes`, default `.md`): for a code file, the zone
  holding it and every zone whose package depends on it, directly unless `[land] reach` is `"chain"`; for a test file a
  zone owns, the zones tied at the longest owned entry, and no dependents; and the consumers of a `[land.contracts]`
  path. `reach` runs only then, and only when such a path exists, else the slot gets the zones as they are. When
  `g7_owner_zones` gives None, the slot gets the zones `g7_commands` took from `reach` (joined with `_code_read_view`'s
  when a code-read document is among the paths), not joined again. The integration steps below use
  the zones unjoined. `compile_steps` is the only production caller of `check_slot_steps` (its `zone-tool check <folder>` steps),
  which shares `check_slot_command` with `g7_check_step`.
  Then come the integration steps those zones reach with `share/codeteam_zone_steps.py` `zone_steps` (D491, called,
  not copied, S-12): without `[land] rit_selector` each zone runs its integration group over the roots the files
  reach; with it a zone that owns a changed non-document file runs that group and every other reached zone only its
  RITs (`share/codeteam_rit_steps.py`). `dan.paths.changed_zones.changed_zones(zones, files, docs, in_scope)` supplies the changed owners: it unions every zone tied at the longest owned entry holding each changed file, excluding paths ending in a `docs` suffix and paths with no owner. The RIT root walk uses `dan.testsel.selector_at_word_start.selector_at_word_start(text, selector)`: it matches the selector literally and case-sensitively when the preceding character is absent or is not an ASCII letter, digit or underscore. Runtime's test selection uses the same predicate for test node IDs and test names (after removing a leading `test_`), and for resolved shell case names; an unresolved case remains eligible.
  The zones are `g7_owner_zones`' (`bin/land_v55/g7_owner_zones.py`) when the team sets `[land] test_owners`: the
  sorted owners (`path_test_owner`'s answer, or on a tie every zone whose own list names the test: the map is asked with the file stem, or with the whole path when the stem has a dot, as in `check.test.ts`) of the tests `codegraph affected` names, from `index_root`'s index (the folder's, else `team.repo`'s), for the non-document paths and of the
  changed test files among them, joined with the `[land.contracts]` consumers of any path that matches a pattern (when every path is a plain
  document there are no tests, so the zones are those consumers alone, possibly none, not None); a
  test the map lists under two or more zones runs every one of them. It gives None, and the zones are production's
  reach from the base, when `test_owners` is unset or empty, a path is a code-read document, neither the folder nor
  `team.repo` has a `.codegraph` index (`index_root`), there is no CLI, `team.repo`'s index is read and a code path is missing from `team.repo`, `affected` fails or answers in another shape,
  or a test has no owner or one that is not a zone of the team. When it gives None and a landing's files include a code-read document (a
  document under a `[land] code_read_docs` prefix; one always gives None), the zones are production's reach joined with the reach of the team with no
  `docs_only_suffixes` and the files without the plain documents (`_code_read_view`), and zone_steps gets that team
  and those files (the check slot keeps the real team), so that document reaches its zone's tests as code does, and a
  plain document still feeds its docs-only zone's reach; the plain documents left out
  of the files reach nothing themselves, but with the suffixes off every tracked document is a naming node in
  `share/codeteam_reaching_tests.py`'s `_nodes`, so a document that names a code-read document can pull in the scripts
  that name it: the view can reach more than code would, never less. `reaching_tests` considers top-level `.py` and `.sh` scripts other than `conftest.py` and `__init__.py`, and nested `test_*.py` and `*_test.py` files, excluding dot folders and `TEST_ONE_SKIP_DIRS`. A changed file inside the test folder that is not a top-level script, including a nested test, selects the whole folder. The landing planner currently retains only top-level reached names when making steps.
  It prints `combined integration tests: run these commands in <folder>, and only these:` and then each command, unindented, between a line
  `--- combined integration test step <i> of <n>: <step> ---` and a line `--- end of combined integration test step <i> ---`. Each command, printed and stored, is `( export GROUP=integration CODETEAM_TEST_GROUP=integration;
  <command>` with `)` on the next line, so a trailing `#` comment in the step command cannot swallow it; it sets both
  variables as Stage 2 does. The export (not an assignment prefix, which binds to a leading `export` only in bash and
  zsh) reaches every part of a compound command; the parentheses run it in a subshell, so a G7 command run by hand in
  a persistent shell leaves neither variable set.
  `codeteam-land <m> combined-tests-run` (the next bullet) is the other way to run the same steps; on a team that runs ccjin at run time it works them out again first.
  The check steps are returned even when no integration test reaches the landing; with neither it prints
  `combined integration tests: none reach this landing` and returns `[]`. With check steps it prints one line telling Nagatha
  to give each error's `<path>:<line>` (not a warning's) to `land-verdict fail` as a `--failure`, wherever it falls
  (the `combined integration check: fails in <folder>` lines name the reached folders the errors fall in; `combined integration check: the failure names no
  reached folder` says none does). The verdict sends back the squash of the zone that is the path's specific owner
  (`bin/land_v55/specific_owner.py`: the zone whose longest owned entry holding the path is neither `.` nor empty; a path held only by
  `.` or empty entries, or tied between zones, has none) or, with no specific owner or when its zone has no squash in the landing,
  each squash `unowned_failure` puts on the path (changed lines on it, V55-BATCH-1) and, when none does, files a
  fix-forward for the zone owning the failing code (orc on a tie or with no owner); that failure does not fail the landing, and the members no failure sends back land through G8 on the other steps' verdict.
  The same line says that a check step that prints `the check could not run:` names no code: it sends no squash back,
  so Nagatha holds the verdict and tells the orchestrator (from S-54: a refusal's file:line picks the squash).
  Whenever there are steps it then prints guidance beginning `combined integration tests:`: give each failure that ran
  to `land-verdict fail` as a `--failure`, starting with its place when it has one and then its printed message. A failure
  naming a missing item goes back to each squash that removed it. Other placeless failures hold no squash and are filed
  to orc; when no failure names a place or a removed item, the base run decides whether the landing publishes, a squash
  goes back, or the batch is held. A check that could not run is not such a failure: it holds the verdict. The waiting record
  (`v55-landing.json`) keeps the commands as `"g7": [{"step", "command"}]`. On a team that runs ccjin it also keeps `"g7_no_checks"` when the landing reaches paths: the reached zones when no integration check covers the batch, else `[]`; `bin/land_v55/g7_steps.py` `g7_steps` works out both, for a single landing and a batch alike (a batch drops the files only comment-only members changed). A comment-only landing or batch has no G7
  lines and no `"g7"`, so it skips the check slot too. In `bin/land_v55/comment_only_squash.py`
  `comment_only_squash(team, commit, base=None)` (the diff is against `base`, else the commit's parent), a changed document under a `[land] code_read_docs` prefix (repo path prefixes,
  default `["roles/"]`; read by `bin/land_v55/code_read_docs.py` `code_read_docs(team, paths)`) counts as code, so such
  a squash is not comment-only and runs G7. G7 and `comment_only_squash` count the `docs/design/` and `rules/`
  documents as code only when a team's `code_read_docs` names them.
- **G7's steps run side by side, or one after another on a ccjin team (`codeteam-land <m> combined-tests-run`, `bin/land_v55/cmd_g7_run.py`).** Needs `[land] v55`. It reads
  the `"g7"` list of the waiting record (`v55-landing.json` in the team's folder; the commands `land-change` or `land_batch` stores) and runs
  every step (`step_results`) in the integration folder, at once on a team that does not run ccjin, one after another in the record's order with the check slot's compile step first on a team that does (every step still runs), with the integration group's environment, each
  command as recorded (it exports `GROUP=integration` itself). On a team that runs ccjin at run time (`runs_ccjin`), it first
  works the steps out again (`g7_steps`) and saves them, with `"g7_no_checks"` when the landing reaches paths, so a landing that waited across the team's move to
  ccjin runs ccjin's steps and `land-verdict` commits G7's receipts. That read, rework and save hold the landing lock; any other team
  runs the saved steps. Starting a run records `g7_started`, `g7_pid` and `g7_birth`; a marker with no pid, a dead process or a pid whose recorded birth differs from the live process counts as absent. A live marker refuses a second run with `combined-tests-run: combined integration tests started at <time> (combined-tests-run pid <pid>) still run` (exit 5). A step's `make zone-test-one` submits to the build queue, so
  on a team that does not run ccjin the queue, not `combined-tests-run`, decides how many builds run together. The steps run with no landing lock held: they run for tens of
  minutes, and `land-verdict` takes the lock itself. Each step is printed as it ends: a step that passed or was skipped (outcome `SKIPPED`: its command exited 8, zone-tool's no check to run) with its outcome line alone;
  On a non-Jin-2 team a step that exits 0 but selects nothing fails when its zone holds an integration test file; a `rits` step uses the relevant RIT files instead. For this check an integration test file counts as a RIT file only if the file itself contains the literal `rit_selector` at a word start; another file in the same RIT root does not count merely because the root contains the selector. An unreadable file does not count. A reached zone holding a relevant test file but having no planned step gets a failing `(no step)` step. This failure goes through the base run. On the base and one-out trials, the zone's G7 selection is replanned from the landing's changed paths; no step, a step that does not pass, or a step selecting nothing fails the replanned selection.
  A failed step (any outcome but `PASS` and `SKIPPED`) is printed with its outcome line, then every line of its output prefixed `  | `, because the
  `<path>:<line>` findings of a check step that `land-verdict fail --failure` needs can sit before the last 30 lines
  `step_lines` keeps. The last line is `combined-tests-run: <p> of <n> steps passed` (`<p>` counts `PASS` steps only: a skipped step proves nothing). Exit 0 when no step failed (a skipped step does not fail), 3 when one
  did; the names of the failed steps are saved on the waiting record as `"g7_failed"`. With no record it refuses (`combined-tests-run: no landing waits for a verdict`); with a record that has no steps it
  prints `combined-tests-run: no combined integration test steps wait` and exits 0. The printed G7 path (`land-change`'s lines above) is unchanged, except that on a ccjin team combined-tests-run's steps are the ones worked out at run time. When comparing a failed combined-tests run, each affected recorded step is rerun whole and compared by step; individual test IDs are not requested, and there is no requested-ID fault.
- **The G7 slow flag (S-37 (a)).** `codeteam-land <m> land-verdict`, on a pass or a fail, first runs
  `bin/land_v55/g7_slow_tests.py` `g7_slow_tests(team, folder, rec)`. It reads the integration folder's
  `.test-record*.json` records of the commands `land-change` printed (a command's `--key`, or its `DIR=<d>` word
  with a key whose first words are `one <d>` and group `integration`), counts only records started at or after
  `land-change`, each once. Each record gives a row with its start (the record's `time`), its end (start plus `seconds`) and, when `build_seconds` is a number, its build. `slow_tests_flag` measures the union of the rows' run intervals, so G7 steps that ran side by side count once and serial steps add, and each step's build is left out. A record's `seconds` is the run, build included: zone-tool starts that clock inside the job, after the queue and lock waits. It applies production's `slow_tests_flag` (900 s, R-26/R-35) and, over the
  limit, logs `{"time", "g7": <the squash's change, or a batch's changes joined ", " in approval order>, "commit": <the squash's commit, or a batch's position>, "slow_tests"}` to `land/landed.log` and calls
  `report_slow_tests` with note head `landing <name>`, stage `combined integration tests` and `slow_squash_request` (its source `stage` is `combined integration tests` and `wo` is the squash's `zone/<zone>`, or every member's, joined ", "), the same follow-up as G4 (closed by
  `codeteam-land <m> squash <zone> --fixes slow#N`). It is a flag, never a hold, and never raises.
- **`codeteam-land <m> combined-tests-check ZONE=FOLDER ...`** (`bin/land_v55/cmd_g7_check.py`), run by each G7 check step
  (`g7_check_step`, under G7's commands). It runs the pinned `ZONE_CHECK_CMD` once in the current folder as
  `sh -c '<cmd> "$@"' zone-check <distinct folders>` (in the arguments' order), or `make --no-print-directory check`
  when it is empty, with `DIR` the folder when there is only one, else `.`. It does not go through `zone-tool check`,
  which prints only the check's verdict lines and the path of its full output. It prints the whole output; on a non-zero exit, one line
  `combined integration check: fails in <folder> (<zone>, ...)` for each folder an error's `<path>:<line>` falls in (the longest folder
  holding it; `.` holds every path; an absolute path is read relative to the current folder). A line starting `error`
  opens an error block and one starting `warning` a warning block; places on an error block's lines count, and a line
  that itself begins with `<path>:<line>` (cctao's findings) counts unless its text after the place (past an optional
  `:<column>` and `:`, and any white space) begins `warning`: such a line ends an error block and its places never
  count. When no error falls in a reached folder the step prints
  `combined integration check: the failure names no reached folder: it is the batch's (<zones>)`. It sends no message: `land-verdict fail`
  attributes the errors and files any fix-forward. Last, always,
  `combined integration check: wall time <s> s`. The step's exit code is still the check's.
- **The approval and its recorded fix (SPEC v5.5 §7.3-7.4, S-3, S-64).**
  - **`codeteam-land <m> approve CHANGE [COMMIT]`** records Kong's approval of CHANGE at COMMIT, which must be its
    current commit (`how` `review`). CHANGE, a change ID or a commit, is resolved once, to its change ID (used only in
    the printed lines) and its current commit; the approval is saved under the zone whose squash out is at that commit
    (`zone_at_commit`, exit 5 when none). Without COMMIT it re-records the approval at the current commit when it is kept
    (below), else exits 3 with `approve <change>: changed since its approval at <commit>; review show
    --since-approval, then approve <change> <current>`. Each approval `approve` saves, here and with `--with-fix`, sends one READY to the integration builder (the `[[assistants]]` entry whose agent is `integration-builder`; a team with none is told nothing). For an ordinary approval of a landing-set member the READY says `it waits for <zones> in set <name>: it lands together with them` while members remain unapproved, held, or without a squash, and `its set <name> is approved: it lands together with its set` when all are approved. Outside a set it says `it crosses no zone: land it now` or `it crosses zones: it may wait for a squash about to be approved`. Docs-seat and carried approvals use the same wording. An approval with `--with-fix` instead says `it lands once the fix request <request> is folded in`, without checking or naming waiting set partners.
  - **`codeteam-land <m> approve CHANGE REVIEWED --with-fix FIX`** is run by Kong in the same review, before the
    fold, while his fix is its own change FIX on top of the squash. REVIEWED is the squash's current commit, the
    one he reviewed. It records the approval at REVIEWED, `how` `review-fix`, with `reviewed` REVIEWED and `fix` the
    text of `codeteam_jj.fix_diff` (`git diff REVIEWED <FIX's commit>`), and prints `approved <id> <reviewed> with
    the fix <fix>; land-change holds it until the fix is folded`. FIX's tree is the squash's tree after the fold and
    its parent is REVIEWED, so this text is what the fold adds to the squash. The fix is stored as that text because it is exactly what the keep compares and it stays readable after
    later rewrites of the change. Its refusals, each recording nothing: no REVIEWED, `approve <change>: --with-fix
    needs the reviewed COMMIT`; REVIEWED not the squash's current commit, `approve <change>: it is at <current>, not
    <reviewed>; review it again`; FIX's parent not REVIEWED, `approve <change>: fix <fix> is not on <reviewed>; make
    it a change on top of the squash`; an empty fix text, `approve <change>: <fix> changes nothing since <reviewed>;
    approve <change> <reviewed>`.
  - **`codeteam-land <m> fix-folder CHANGE`** cuts the folder Kong makes his fix in, before `approve --with-fix`.
    CHANGE is a change ID or a commit ID of the squash. It resolves CHANGE with
    `codeteam_jj.current_commit`, then finds the zone as `land-change` and `send-back` do, with
    `bin/land_v55/zone_at_commit.py` `zone_at_commit(team, commit, what)`: the first of `v55_zones` whose
    squash out (`zone_squash_commit`) is at the current commit; none is refused, exit 5 as in `land-change`, with `fix-folder
    <CHANGE>: no zone's squash out is at <commit>`. Then it reads the zone's `zone_folder_paths` (its paths, deps', root_files, the `conftest.py` files above them), whose refusal also exits. Only then does it make the
    parent folder: the folder holding `guard_ledger`'s ledger, with `~` expanded, else `<root>/exchange/<guard>`. A refusal
    before the folder is added leaves no fix folder; a failure after it (a failed sparse set, or the read of the
    folder's commit) leaves the folder; and `fix_folder` can leave a parent folder this made empty.
    It calls `codeteam_jj.fix_folder` with that parent, the change and those paths. It prints `folder: <folder>`, `workspace: <name>`,
    `commit: <commit>` and `change: <change>`; when CHANGE is a prefix of neither the change nor its current commit,
    `<CHANGE> is not the change's current commit; the folder is on <commit>: review it again before approving`;
    then `after the fold, save the folder, then remove it:`, `cd <folder> && ccwuji save "<sentence>"` and last
    `ccwuji folder remove <folder> --actor codeteam-land`. A library refusal exits 1 with `fix-folder <CHANGE>: <error>`; without [land] v55 it exits with `fix-folder needs [land]
    v55`.
  - **The record** is `approvals/<commit_id>.json`: `{commit_id, zone, approved, how, previous}` (no `change_id`),
    plus `reviewed` and `fix` when recorded with `--with-fix` or carried by a re-record, plus `published: true` once published.
    `bin/land_v55/approval_files.py` `approval_files(team)` lists the records with their paths (a file that is
    unreadable or not a JSON object is left out; an old-form `approvals/<change_id>.json`, with no `zone`, is listed
    too). `zone_approvals(team, zone, commit=None)` keeps those of the zone's squash out: each whose `zone` is the zone
    and not `published`, and an old-form record whose `commit_id` is `commit`. `bin/land_v55/approval_record.py`
    `approval_record(team, zone, commit=None)` returns the newest of them by `approved` (a record with a `zone` before
    an old-form one), else None; `approved_commit(team, zone, commit=None)` is its `commit_id`.
    `save_approval(team, zone, commit_id, how, previous, reviewed=None, fix=None)` writes the record, then removes the
    zone's other unpublished records and the old-form record at `previous`; a re-record (`re-record`,
    `re-record-fix`, and S-3's re-record after a zone move) carries the replaced record's `reviewed` and `fix`, and a
    plain `review` clears them. `mark_approval_published(team, zone, commit)` sets `published: true` only on the zone's
    unpublished record whose `commit_id` is `commit`, the published squash's commit (`publish_landing` passes the
    record's commit; `publish_batch` passes each member's commit, for every member before any member's publish), so
    the zone's next squash needs an approval of its own: a waiting approval of that next squash stays unpublished. `drop_approval(team, zone,
    commit=None)` removes the zone's unpublished records and the old-form record at `commit`; `send-back`,
    `squash-withdraw` (through `drop_squash_review`) and `land-verdict fail` (`fail_landing`; `fail_batch`, for each
    failing member with failures of its own) call it.
  - **`bin/land_v55/approvals_lock.py` `approvals_lock(team)`** is a context manager holding an exclusive lock on
    `<team dir>/approvals.lock` for the block only. It serialises an approval's removal (`drop_approval`) with a moved
    zone's re-record (`rerecord_if_approved`), which runs after the landing lock is released, so a re-record cannot bring
    back an approval dropped while the zone moved. G8 (`publish_landing`, `publish_batch`) holds it from its second review
    read through the move of base (the push), so an approval dropped during that window waits for the move;
    `send-back` holds it across its git read of base and its record write, `squash-withdraw` across its git read of base
    and its withdrawal record's write (and again to remove that record when the withdraw fails after that write with the
    squash still out), `sent-back-drop` across its record's read and write, and G6's `check_landing_approval` across the
    re-read and save of a kept approval, before the squash's landing-hold lock is taken. The lock is not re-entrant:
    nothing run inside it takes it again, and the landing lock is never taken inside it (the order is landing, then
    approvals, then the landing-hold lock; that one is never held around either).
  - **`bin/land_v55/commit_on_base.py` `commit_on_base(team, commit, what) -> bool`** is whether `commit` is on the
    team's base branch (`git merge-base --is-ancestor` against `refs/heads/<base>`, base from the manifest, `main` by
    default): git's exit 0 is True and 1 is False. Any other exit is a read that cannot answer: it dies (exit 1) with
    `<what>: cannot tell whether <commit> is on <base>: git merge-base exited <n>` and git's first stderr line after a
    colon when there is one. It takes no lock: its callers hold the approvals lock around it.
  - **The hold.** While the record has a `reviewed` and a non-empty `fix` and the change is unchanged since
    `reviewed` (`unchanged_since`: the fix is not folded in yet), `land-change`'s approval check exits 3 with
    `land-change <change>: held: the fix approved with it at <reviewed> is not folded in yet; fold it into
    <change_id>, then land it again`, writing nothing (the approval stays recorded). In a batch this is a member
    refusal: `land_batch` prints `skipped <id>: it waits for the next batch`, and the batch never lands it; later members still land, except the rest of its landing set, which is held (`held <id>: <skipped id> was skipped; it
    waits for the next batch`). Before the fold a zone move leaves the squash unchanged, so S-3 re-records the approval at the moved
    commit, carrying `reviewed` and `fix`, and the hold still applies.
  - **The keep.** `bin/land_v55/kept_approval.py` `kept_approval(team, zone, approved, current)`, called
    by `land-change`'s approval check, by `approve CHANGE` and by a zone move's report (below), keeps an approval in two ways: S-3, `unchanged_since`
    from the approved commit (`re-record`); or
    the record has a `reviewed` and a non-empty `fix` and what `show` gives for the change since `<reviewed>`
    (`ccwuji rereview <reviewed> <current>`'s lines) is still exactly that fix (`re-record-fix`). Either way the caller re-records it at the current commit through `bin/land_v55/save_kept_approval.py`
    `save_kept_approval(team, zone, change_id, current, kept, approved, *, moved=False)`, which saves it (`save_approval`) and
    prints `re-recorded <id> <commit> (no change since <approved>)` or `re-recorded <id> <commit> (only the recorded fix since
    <reviewed>)`; so after the fold, `land-change` or `approve
    CHANGE` re-records the approval at the folded commit. Any other change voids it as before: exit 3 with the same
    text, and Kong reviews it again. In `land-change`'s approval check (`check_landing_approval`) the re-record runs under the approvals lock
    after reading the approval again: one a `send-back` or withdraw dropped since the first read is refused with exit 3
    (`land-change <change>: its approval at <approved> was dropped; Kong reviews it again`) and nothing is saved.
  - **The keep after a zone move.** `bin/land_v55/report_moved_zone.py` `report_moved_zone(team, key, move, base,
    change_id, approved)`, called by `move_zones_onto`, hands a squash a move reports `"changed"`
    to `bin/land_v55/keep_moved_approval.py` `keep_moved_approval(team, key, move, base, change_id, approved)`,
    which calls `kept_approval(team, zone, approved, squash_commit)` when an approved commit is recorded
    (`approved`, read before the move by `move_zones_onto` with `approved_commit`). Kept: it calls `bin/land_v55/save_kept_approval.py` `save_kept_approval(..., moved=True)`, which saves the approval
    at the moved commit (`save_approval`, how `re-record` or `re-record-fix`) and prints `re-recorded <id> <commit> (moved, no change since <approved>)` or `re-recorded <id>
    <commit> (moved, only the recorded fix since <reviewed>)`, and sends Kong no review request. Not kept, no
    approved commit, or a `JjError` from the check (caught there, so the later zones are still reported): Kong gets the request `<id> of zone/<zone> changed in the move onto <base>; review it: show <id>
    --since-approval`.
  - **The live checkout.** `bin/land_v55/publish_landing.py` `publish_landing`, which publishes a lone squash (and each
    batch member after `publish_batch`), moves the team's live checkout onto base itself when this publish moved base
    from its recorded position (`move_live_checkout`; a batch member's publish, base already there, leaves it be): a
    clean checkout moves (`git switch --detach <base>`, SPEC v5.5 §9 step 8), and a dirty one
    stays where it is and gets one NOTE naming its changed paths, except that an unstaged LFS file, smudged or holding its
    committed pointer, whose pointer the base keeps does not make it dirty: it moves with the checkout and keeps its
    content (`lfs_pointer_kept`). When the checkout holds `v2/bin/codeteam2`, the codeteam2 loops running from it then restart (`restart_repo_loops`) only if the diff from the recorded base
    touches loop code (`restart_targets`' `loops`, as in the batch bullet below), or there is no recorded base, or the
    diff or a program file cannot be read. In codeteam's own checkout (`own_checkout`) it also requests the build
    queue's restart (`request_buildq_restart`, with the changed `bin/codeteam-buildq` and `bin/buildq/` files) when
    `restart_targets`' `buildq` is set, or there is no recorded base, or the diff or a program file cannot be read; a
    dirty checkout requests nothing. When the checkout holds `bin/codeteam-land`, it requests the landing runners' restart (`request_runner_restarts`; each runner of that program restarts between jobs) under the same conditions with `restart_targets`' `runners`; a failed request is a NOTE. A failed status or move, a failed restart, or a failed request is a NOTE and never
    raised past the publish. It appends the landing's row to `land/v55-published.jsonl` (`bin/land_v55/published_row.py`
    `published_row`): `{time, commit, change_id, zone, landed}`, where `commit` is the target where base moved and `landed` the
    integration commit its own land made (with `wos`, the work orders `squash_wos` reads: the `Wuji-Request` trailers, or `Request:`
    tokens, of the squash's source commits; absent when they cannot be read), and `no_build` when the landing record has one.
  - **The docs stamp.** On a v5.5 team with `[land.docs]` enabled the stamp is made in the landing, before G7 (or before the publish when G7 is
    skipped), by `bin/land_v55/core/docs_pass/stamp_in_landing.py` `stamp_in_landing` (called first by `wait_for_verdict`): one
    `docs-stamp-<first 10 characters of the landing's position>` commit on integration, made by `ccwuji commit-files` (message
    ending with a `Docs-Stamp-Covers:` trailer naming the change IDs, then `Made-By: codeteam-land`), so G7 tests it; a squash
    a `Docs-Stamp-Covers` trailer in the base's history names is not owed again. It stamps every governed document owed by published squashes no stamp on the base
    covers (`owed_published`). Each stamp is recorded in `land/v55-stamps.jsonl` as
    `{time, name, commit, made_by, covers}`, `commit` null when the owed squashes owed no document or the stamp changed
    nothing. A failed stamp writes a `{time, change_id, docs_stamp_error}` row
    to `land/landed.log` and never holds the publish; its rows are made again in the next landing (a failure after the commit leaves it, and its trailer covers those rows).
  - **The moves record.** `bin/land_v55/move_zones_onto.py` `move_zones_onto(team, base, zones, published=None)` keeps
    `land/v55-moves.json` (`MOVES_FILE`), keyed by bare zone name: the put-off zones (`"later"`), the refused ones (`"conflicted"`) and the
    failed ones as `"failed: <error>"` stay listed, and `bin/land_v55/retry_zone_moves.py`
    `retry_zone_moves(team)` retries them at each queue-run pass that gets past its restart and position checks: each
    listed zone that has a folder or a `zone/<zone>` branch is tried onto base again (one put off, conflicted, refused or failed again stays listed), and a zone with
    neither that holds a failure, a conflicted or refused move or a published mark stays listed, unmoved, until one returns or a publish's zones omit it (a
    put-off one with neither leaves the record). A zone whose squash a running landing holds (the waiting
    landing record names it, from G6 until G8 publishes it or it is sent back, withdrawn or failed by `land-verdict`) is not
    moved: it is kept as `later` (`published: later` when it is the published or a marked zone) and retried each pass,
    printing `zone/<zone>: not moved: a running landing holds its squash; it moves once that landing lets it go` once.
    Every zone's move takes its ZIT lock, then its landing-hold lock (`hold_checked`, the `try_lock` `move_zones_onto` passes), and reads
    `LANDING_FILE` again before it rebases: a zone whose squash a landing took since the first read is kept as `later` the same way.
    A moved zone leaves the record and its folder, if it has one, is widened
    to its zone's folder paths at the new base (`widen_zone_folder`; best effort, but it waits with no deadline while ccwuji's folders lock is busy), and `move_zones_onto` removes a
    record left empty; `publish_landing`'s raise path (below) can write `{}` when it keeps nothing, and the next pass
    past its checks removes it when its checks pass (when the library refuses, it stays). Before its first move, `move_zones_onto`
    records each zone it is about to move as `failed-after-publish` (with the published mark, `published: `, for the
    published zone and for zones already marked), so a command that dies mid-moves leaves them for `retry_zone_moves`; its
    final save takes those values as its own. A failure prints `zone/<zone>: failed: <error>` and sends
    the orchestrator `NOTE move of zone/<zone> failed: <error>` unless the record already holds that same failure for
    the zone; a pass that puts the zone off in between replaces it, so the same failure after that is sent again.
    `bin/land_v55/moves_record.py` `moves_record(path)` is the one reader of the record (for `move_zones_onto`,
    `publish_landing` and `retry_zone_moves`; each call reads it once, so a retry pass reads it twice): a missing or unreadable file, text that is not JSON and
    JSON that is not an object all read as `{}`, with no exception for those cases; so a damaged record is replaced by
    the next write, and `retry_zone_moves` on one moves no zones and removes it when its checks pass (when the library refuses,
    it stays for the next pass). When the moves raise after a publish, `publish_landing`
    replaces the record with the folderless failures it held and `"failed-after-publish"` for every zone with a
    folder or a branch, and exits 1 with `<step> <change>: moves after the publish failed: <error>; every zone with a folder or a branch is
    retried at the next queue-run pass that gets past its checks, and a failed zone with neither stays listed until
    one returns`. On
    both paths one snapshot of which zones have a `zwt/<zone>` folder or a `zone/<zone>` branch (`zone_movers`), taken by the caller, decides each zone, and
    `bin/land_v55/folderless_failures.py` `folderless_failures(zones, movers, previous)`, which reads no disk,
    keeps a listed zone outside that snapshot that holds a failure, a conflicted or refused move or a published mark (a string starting `"failed"`, `"conflicted"`, `"refused"` or `PUBLISHED_MARK`) as it is, with no print and no NOTE,
    until a pass finds its folder or branch and moves it or a
    pass's zones omit it; a put-off zone with neither leaves the record. After the moves, `publish_landing` cleans
    no zone folder: no `make clean` and no `make clean-builds` (SPEC-build-output-clean §2).
- **A landing is a batch (rule 13, SPEC v5.5 §8, Bob 2026-11-17).**
  - **`codeteam-land <m> land-change [CHANGE] [--all]`.** With CHANGE it lands that one squash as before (exit 2 for a landing set's member: see Landing sets). With no
    CHANGE, or `--all`, it lands every approved squash that waits as one batch: `bin/land_v55/batch_queue.py`
    `batch_queue(team)` lists the squash out of each v5.5 zone with a folder that has an approval (`approval_record` of the zone, at the squash's commit for an old-form record; a zone whose
    squash is divergent does not queue, nor does one whose squash's change ID is held: a held squash counts as unapproved), in the order of the approval
    record's `approved` time (ties by change ID; a landing set's members queue together, see Landing sets). None waiting prints `nothing to land: no approved squash waits`
    and exits 0; one waiting is exactly `land-change <it>`. CHANGE with `--all` exits 2 with `land-change: name a
    change or --all, not both`. A waiting landing refuses, naming every waiting change ID.
  - **G6 for a batch.** `bin/land_v55/land_batch.py` `land_batch(team, change_ids, conflicted=None, zones=None)` lands each member in order
    (through `land_under_zit_lock`) holding no ZIT lock: `squash_out` is asked in `team.repo`, reads the squash change ID and resolves it to its commit, then reads the change ID again, which must still match (a withdrawn change ID is retired and never returns, SPEC v5.5 §7 step 6). Then, under the zone's landing-hold lock (`landing_hold_lock`: an lock on `team.dir/v55-hold-<zone>.lock`), it writes the member into `LANDING_FILE`, reads the squash commit again and merges; a commit that moved, a merge that raises and a conflict take the member back out of the record. A member whose change ID no longer matches or whose approval no longer holds prints `skipped <id>: it
    waits for the next batch`, and the rest go on; only a skipped member's own landing set waits with it (see Landing sets); a conflicted member is sent back to its zone (`conflicted <id>: back to zone/<zone>`,
    `refuse_conflicted_landing` with `go_on=True`) and the rest go on (a skip lets them too; a skipped or conflicted landing set member also
    takes its set's landed members off: see Landing sets). Each squash's added paths and move destinations are also checked against integration's layout, or the squash's own layout when it changes that file. A layout refusal prints the reasons and `refused <change>: back to zone/<zone>`, sends the zone coordinator a REQUEST, and lets the other members proceed; ignored paths are not checked. Each landed member prints `landed <id> on
    <integration> at <position>` and the waiting record is saved after each, with `changed` (one landed: that member's own
    files; two or more: the landed members' own files in member order, each once). After the last
    member it reads the landing's change list once (`landing_list` over base..the final position), so the list is
    printed once per batch; it is the `changed` of the record `land_batch` returns, which its caller saves. It exits 0 when anything landed, else 2 when any conflicted, else 3.
  - **The waiting record of a batch** (`v55-landing.json`, two or more landed) is `{"batch": [member, ...],
    "position", "base", "changed", "time", "g7" | "no_build"}`: `changed` is the landing's change list over base..position (`landing_list`), and
    each member is `{"change_id", "commit", "zone", "position", "changed"}` (its own files, plus `"v55_set"` for a landing set member), with `no_build` when it
    is comment-only. One landed keeps the single record's shape. `bin/land_v55/landing_members.py`
    `landing_members(rec)` returns `rec["batch"]`, or `[rec]` for a single record. `waiting_landing(team)` returns
    the list of change IDs waiting for a verdict (`[]` when none).
  - **G7 once per batch.** `bin/land_v55/wait_for_verdict.py` `wait_for_verdict(team, change, rec, folder,
    step)` prints one set of G7 commands for the union, less the files only comment-only members changed (a
    comment-only member adds nothing to it); when every member is comment-only the batch publishes at once (only when the whole diff from
    the record's base to integration's tip is comment-only too; the publish then passes `comments_only=True`). It
    prints `batch: <n> squashes wait for one verdict: <id> ...`.
  - **`codeteam-land <m> land-verdict [CHANGE] pass|fail [--failure TEXT ...]`.** CHANGE is optional and may be any
    member's ID; the verdict covers the whole batch. The G7 slow flag runs once per batch, naming every member. A pass on a landing Wuji already published (`wuji_published` finds base equal to integration) finishes it instead: `publish_batch` or `publish_landing` with `published=<commit>`, which records no evidence, takes no approvals lock and publishes nothing again, then runs every after-publish step, the live checkout moving from the record's base. It refuses, exit 3 with the record left waiting, when G7's receipts commit or origin's base (when `ls-remote` reads it) is not integration's. On pass, `bin/land_v55/publish_batch.py` `publish_batch(team, rec, folder, step, g7_passed=False, comments_only=False, no_new_failure=False, published=None)` moves the
    base once and, when base moved from its recorded position, moves the team's live checkout onto base when its
    working copy is clean (`move_live_checkout`: `git switch --detach <base>`); a dirty checkout stays where it is and gets one NOTE naming its changed paths, except that an unstaged LFS file,
    smudged or holding its committed pointer, whose pointer the base keeps does not make it dirty: it moves with the
    checkout and keeps its content (`lfs_pointer_kept`). When the checkout holds `v2/bin/codeteam2`, it then restarts the codeteam2 loops running from it (`restart_repo_loops`) only if the diff
    from the recorded base touches loop code (including runtime Python files under `lib/dan/` and these current or retired paths in `restart_targets`: `bin/codeteam`, `share/codeteam_launchd.py`, `share/codeteam_runner_jobs.py`,
    `share/codeteam_detached_wo_branches.py`, or a file under `v2/codeteam2/`, `v2/bin/`, `bin/land_v55/session/` or
    `share/codeteam_launchd_`), or when there is no recorded base or the diff or a program file cannot be read. In
    codeteam's own checkout it also requests the build queue's restart (`request_buildq_restart`, with the changed
    `bin/codeteam-buildq` and `bin/buildq/` files) under the same conditions with `restart_targets`' `buildq`; a failed
    request is a NOTE. When the checkout holds `bin/codeteam-land`, it requests the landing runners' restart (`request_runner_restarts`; each runner of that program restarts between jobs) under the same conditions with `restart_targets`' `runners`; a failed request is a NOTE. Then it records each member as published in order (its `land/v55-published.jsonl` row, `published <id>`,
    fixes closed, NOTEs and review through `publish_landing`). Before publishing, if `team.repo` has HEAD attached to
    the base, it is detached at its current commit without changing the tree; a failed detach emits one NOTE and
    publishing continues. A Wuji refusal because the base is checked out leaves the landing intact: nothing is reset
    or sent back. It exits 3, names every worktree path, gives a `git -C <path> switch --detach` step for each, and
    says to repeat the same command. A refused publish (the base moved, or a member sent back or withdrawn after it landed, `unapproved_members`) resets the batch. A member so found leaves with its set partners and its zone is told; the rest land again from G6 and publish through G8 with no second G7 (`reland_rest`). If none of the rest lands again, the publish refuses, exit 3. A single landing so found is refused with base unmoved, exit 3 (`publish_landing`). A refused move of base names `land-change --all`. Each member's record carries `review_commit`, its own squash commit, so its review request
    (`bin/land_v55/ask_review.py` `ask_review`) reads that member's change (`git diff <commit>^ <commit>`), not the
    batch target.
  - **Landing patrol reads.** `queue_stop(ports, team)` returns `stopped` from the stop file's existence, its object `record` or null, the last nonblank queue-log line containing `landing queue stopped` as `stop_line`, whether that line is the last nonblank line as `stop_line_last`, and the log mtime as `logged_at`. A missing log gives no line or mtime; other log read errors propagate. `request_rebases` lists open work orders in record filename order with `wo`, `zone` and integer `rebases` (zero if missing or non-integer). `held_requests` lists open work orders with a truthy `held`, sorted by `wo`. Both omit malformed records and those without string `wo` and `zone`. `carried_rows` returns a work order's object check rows containing `carried_from`, in file order; a missing file gives an empty list.
  - **Landing on Windows.** Landing uses a null UID where `getuid` is unavailable and a null local load where `getloadavg` is unavailable. `service` exits 1 with `service: launchd jobs run on macOS only` off macOS or without a UID. A build-queue restart without a UID reports launchd unavailable and asks for a manual restart. On Windows, `GIT_SSH_COMMAND` defaults to `ssh -o ConnectTimeout=20 -o ServerAliveInterval=15 -o ServerAliveCountMax=4 -o BatchMode=yes`; an existing command is kept when it contains `BatchMode=yes` and neither `timeout` nor `codeteam-own`. On other platforms the default prefixes that SSH command with `<bin>/codeteam-own /usr/bin/timeout 900`, and an existing command is kept only when it contains `BatchMode=yes`, `timeout` and `codeteam-own`.
  - **Remote deadlines.** Landing's remote git calls use `[land] git_remote_timeout_seconds` (default 120 seconds); local git calls do not. This covers zone push and read-back, the keep-unique-work zone check, heads push and read-back, finish-check `ls-remote`, keep-sync fetch and validation push to another host. A zone-push deadline prints `land <zone>: not landed: git remote call timed out after <N>s (...)` and sends a NOTE to the orchestrator, not creator. A finish-check `ls-remote` deadline warns and uses the local base; a validation push reports its timeout.
  - **Policy shadow records.** Each G6, G8 or moved-approval shadow evaluation appends a `kind: run` row to `<team root>/results/policy-shadow.jsonl`, with `site` (`land`, `publish` or `moved-approval`), transition, revision, scope, UTC `at` and `agreed`. The latter is true or false when both answers exist, otherwise null, including an evaluation fault. A disagreement or `PolicyFault` row precedes the run row in the same locked append. A publish stopped at an unapproved member does not evaluate or write a row. A write error emits a NOTE and does not stop work; the existing decision remains authoritative.
  - **Push published heads.** After Wuji publishes, a single landing pushes the landed base commit fast-forward only to `refs/heads/<base>` on the manifest's top-level `heads_remote` and reads that ref back. A batch does this once, not once per member. Integration is never pushed. An unset, empty or `none` remote skips the push. The outcome is recorded as a `heads_push` row in `land/landed.log`; a deadline on either remote call takes precedence as outcome `timeout`, logs `heads_push: timeout`, prints `heads push timeout: ... timed out after <N>s` and exits 7. A failed push or mismatched read-back prints one stderr line with the remote, ref and expected and observed hashes (or `unread`) and exits 7. `land-change` and `land-verdict` can therefore exit 7 after publication; in a batch a member's own exit takes precedence. The integrator can run `codeteam-land <m> heads-push` to retry the push and read-back for the last published row without rerunning tests; it refuses with exit 5 if no remote or published row exists.
  - **Fail on a batch.** `bin/land_v55/fail_batch.py` `fail_batch(team, rec, folder, failures)`:
    `bin/land_v55/placed_failures.py` `placed_failures` first files each `--failure` that does not start
    `<path>:<line>` to orc through `g7_fix_forward` (before integration or any member changes, so it is filed even when
    every member goes back), and only the placed ones go to `failing_members` (none placed: no member fails).
    `bin/land_v55/failing_members.py`
    `failing_members` gives each placed failure first to the squash of the zone that is the path's specific owner
    (`bin/land_v55/specific_owner.py`), else (no specific owner, or its zone has no squash in the batch) to the members
    `unowned_failure` names (changed lines on the failing path); it returns those members' failures and the failures no
    member matched, which
    `unowned_failure` has filed through `g7_fix_forward`, or found already open. `bin/land_v55/reset_batch.py` `reset_batch` puts integration back on base; `fail_batch` then
    drops the approval (`drop_approval`) of each failing member with failures of its own (a set partner keeps its own) and
    sends back only the failing members and their set partners in the batch (see Landing sets) (`failed <id>: integration back on <position>; back to zone/<zone>`). The rest (every member when none fails) are
    re-merged in order (`land_batch`: a member skipped there waits, and the later ones go on, except the rest of its landing set: see Landing sets) and published through G8; G7 does not run again for them.
  - **A failure of a landing (a batch, or one squash) (V55-BATCH-1, Bob's rule)** whose path has no specific owner, or whose owner's zone has no squash in the landing, is decided by
    `bin/land_v55/unowned_failure.py` `unowned_failure(team, folder, rec, failure)` alone (the second tier). The failing test's path is
    every `<file>:<line>` in the failure text (the test's file:line first, then its stack) plus, with a CodeGraph
    index in the folder, or in `team.repo` when the folder has no `.codegraph` (a symlink, broken or not, counts as
    one; the repo's index is read with the same relative paths), the innermost function enclosing each frame and each
    CodeGraph callee of the test's function (`_path_ranges`). The root is chosen in one place,
    `bin/land_v55/index_root.py` `index_root(team, folder)`: the folder when it has a `.codegraph` and `team.repo`
    otherwise (a `.codegraph` in the folder that cannot answer never falls through to the repo's).
    `bin/land_v55/function_ranges.py` `function_ranges(team, folder, path, line)` reads
    `<root>/.codegraph/codegraph.db` read-only and gives the innermost function or method whose start..end lines
    (inclusive) enclose the line: `[]` when none does, `None` when the index cannot answer (a symlinked `.codegraph`,
    no db, a `.codegraph` or db that cannot be checked, such as on a permission error, since `host.os.path` answers
    False then, a sqlite error, or the file not indexed). `bin/land_v55/failing_test_callees.py`
    `failing_test_callees` asks `codegraph callees -p <root>` with a large `-l`, and is `None` unless the answer is
    whole by `share/codeteam_codegraph_complete.py` `codegraph_complete`: at its top level and in every definition,
    not truncated and listing at least its total. A member is on the path when one of its diff hunks
    (`bin/land_v55/squash_hunks.py`
    `squash_hunks`) overlaps one of those functions. Without a CodeGraph index in either place, or
    when a CodeGraph call cannot answer, the frames alone decide, by file: a member is on the path when its own diff
    (`squash_hunks`, not the record's `changed`) changed a file a frame names, and it prints `no CodeGraph index in
    <folder>: matched on the failure's stack frames alone`. Every member on the path goes back with the failure by
    file:line. None on the path: nothing goes back for it, and
    `bin/land_v55/g7_fix_forward.py` `g7_fix_forward(team, rec, where, failure)` files a finding by `G7` in
    `findings/<first member's change ID>.json` (severity 2, kind test, `zone` the file's fix-forward owner,
    `bin/land_v55/fix_forward_owner.py`: the one zone whose longest owned entry holds it, `.` counting least, so a path
    only one zone's `.` holds stays that zone's; `orc` when none does or on a tie) and sends one REQUEST starting
    `FIX-FORWARD <fid> |` to the owner's coordinator (`finding-drop` withdraws it). It prints
    `no squash in the batch lies on <file:line>'s path: back to zone/<owner> as <fid>`; this failure alone holds nothing back: the members no failure sends back publish (a batch's rest through G8, or the squash when no failure lies on its path). An
    open `G7` finding with the same `<file:line>` instead prints `<file:line>: fix-forward <fid> is open for it; no
    second fix-forward is sent` and files and sends nothing. With `where` None (a failure that names no place, from
    `placed_failures`) the owner is `orc`, `where` is `G7`, and the REQUEST goes to the orchestrator; it prints
    `placeless G7 failure (<failure>): to zone/orc as <fid>`. An open `G7` finding at where `G7` with the same text
    instead prints `<failure>: fix-forward <fid> is open for it; no second fix-forward is sent` and files and sends
    nothing.
  - **Fail on one squash.** `bin/land_v55/fail_landing.py` `fail_landing`: `placed_failures` first files each failure
    that does not start `<path>:<line>` to orc, as on a batch; `land-verdict fail` with no `--failure` exits 2 before the G7 slow flag; so does a fail whose record's `g7_failures` is missing or empty, before the base run, with the landing left waiting. When no
    failure names a place, or the squash owns no failure (its zone is no placed failure's path's specific owner and its changed lines lie on no such failure's path; `failing_members`), the base run decides (`off_path_failure`); otherwise
    integration goes back on base, the squash's approval is dropped (`drop_approval`) and the squash goes back to its zone's coordinator with only the failures it owns.
- **Landing sets (SPEC v5.5 §17).** Landing sets on ccwuji come with wave B, after the switch: no command makes or lands one. A set named before the switch stays in `land/v55-sets.json` (`SETS_FILE`): `{NAME: {"members": [{"zone", "wo"}, ...], "named", "squashed": {ZONE: change ID}, "g4": {}}}`.
  - **`codeteam-land <m> set NAME ZONE:WO ZONE:WO ...`** (`bin/land_v55/cmd_set.py` `cmd_set`) exits 2 with `set NAME: landing sets on ccwuji come with wave B, after the switch`, nothing written. **`set NAME --end`** exits 2 when members are given, for a name `SETS_FILE` does not hold (`set NAME: no such set`), and while a member zone has a live request (`set NAME: its zones have live requests; landing sets on ccwuji come with wave B, after the switch`). Otherwise it takes each live request record of the member zones that carries `v55_set` NAME (held ones too) out of the set (`release_set_folders`: the record loses `v55_set`, `partners` and `merge_parents` and is saved, printing `set NAME: <wo> taken out of the set`; its folder is not touched) and removes the set (`end_set`), printing `set NAME: ended`.
  - `bin/land_v55/zone_set.py` `zone_set(team, zone)` reads `SETS_FILE`: a zone a recorded set holds exits 2 (`zone <zone> is in landing set <name>: landing sets on ccwuji come with wave B, after the switch`), else it returns None. `wo-cut`, `join`, `zit`, `squash`, `would-merge` (for every zone of the team), `land-change CHANGE`, `batch_queue` (so `land-change --all`) and `land_batch` call it; `finish_ended_folders` calls it for a record carrying `v55_set`. `join` also exits 2 for a record that names a set (`v55_set`). Beside it,
    `land/v55-holds.json` (`HOLDS_FILE`) holds `{change_id: {zone, by, at, because}}` (`land-hold CHANGE`), keyed by change ID, so a hold outlives a re-recorded approval, a rework and a move.
  - **`wo-cut ZONE WO`** (`bin/land_v55/wo_cut_folder.py`): every record it makes holds `cut_paths` (the paths as given, None for the whole zone, beside the expanded `paths`, so a widen re-expands them) and `zone_boundary`: the zone commit the request's
    own commits sit on, so `<zone_boundary>..HEAD` is its own commits
    (`bin/land_v55/zone_boundary.py`). `wo-cut` sets it to `base`. Each `join` records it again from the zone commit read
    under the change lock, through `zone_boundary(rec, zone)`: a request never joined (no `joined` in its record) gets the zone commit; for
    a request joined before, the recorded boundary stays when that zone commit is one of the request's own commits, or
    when the request has own commits and all are already on the zone, and otherwise it becomes the zone commit. A record with none reads `base` in its place until a `join` records it. After zone moves, each live unjoined request in a moved zone, held requests included, follows its folder's settled ccwuji base when that base changed and is an ancestor of both the folder's HEAD and `zone/<zone>`. A paused replay, missing or unreadable folder, failed ancestry check, or record that vanished, joined or changed tree leaves its boundary unchanged; the original `base` is not changed. Per-record failures are reported without hiding a zone-move failure. The zone folder's add or widen, the request folder's add and its widen each wait with no deadline while ccwuji's folders lock is held (`ccwuji_folder_retry`).
    For a `--with` partner whose tip is not on base, `wo-cut` prints and records an advisory naming the partner, tip and the routes of landing its zone first or recording a landing set; join shows the recorded advisory. A partner on base or in the zone's landing set gives no advisory, nor does one whose history cannot be read. The advisory describes the state at cut time.
  - **`join WO`** (`bin/land_v55/cmd_join.py`) first runs `bin/land_v55/carry_receipts.py`: on a team that runs ccjin (as selected below), when every path git's status lists is under `validation/jin/`, they are saved with one
    `ccwuji save receipts` naming each path, and the join brings that commit with the request's commits; a folder with any other unsaved change is not saved and join refuses it as
    uncommitted, and a refused save fails the join (exit 1). On a Jin team, when the zone tip is not an ancestor of the request's HEAD, join first rebases the request onto that tip and then proves it there; `zone_boundary` becomes that tip only after a clean move. Then, under the zones' change locks, `codeteam_jj.join` brings the request's last commit onto the zone and the record is saved with `zone_boundary`. It prints `joined WO:
    zone/ZONE`, then removes the request folder and its build output. Before disposal on join, `folder-remove`, the ended-folder sweep or a folded fix folder, the landing tool probes and runs the folder's own `make clean` if a root `GNUmakefile`, `makefile` or `Makefile` exists; otherwise it runs `make -C <folder> -f <tool>/zone/zone.mk zone-clean`. It records the command, whether it ran, exit and output byte count as `make_clean` in the live or retired request record when one exists. A folder that is not its own work tree top is refused without running make, is kept, and has the refusal recorded. A failed or absent target, including a missing tool `zone.mk`, also keeps the folder; each such clean prints one kept line. Land removes `MAKEFILES` and `CODETEAM_HOME` from the environment of every clean make it starts. A build-output folder containing a git-tracked file is kept by joined-folder cleanup and skipped by idle cleanup; when Git cannot list its tracked status, it is treated as tracked. A failed clean of a folded fix folder keeps that folder and the fold continues without carrying its failed reviews. On successful join cleanup, the tool deletes the folder's root-level
    `.test-record*` files (the zone tool's test records; a join does not carry them to the zone), removes the ccwuji request folder, and keeps the record as `WO.retired.json` with `removed_by` "join". A removal that fails leaves the join standing, prints `kept WO: <reason>; folder-remove WO removes it`
    (the reason is the library's or the file system's error, or `<tree> not removed`), keeps the record live with "joined", and exits
    6. No zone integration test run removes joined folders. On a non-Jin-2 team, after a clean rebase onto a moved zone, join compares files changed since the last clean tool-check commit with the request's and its partners' changed files. It widens each side through uncapped `ccting affected`, separately for each default test glob (`test_*.py`, `*_test.*`, `*_tests.*`, `*Tests.swift`, `tests.rs`) and each `[land] test_globs` entry. An overlap reruns the request tests and exits 3 (`moved WO: rebased onto zone/ZONE; run the request's tests again, then join again`); without an overlap the tool-check record carries and the join proceeds. Unindexed data files meet only by direct overlap. A cut-short answer, or an indexed-kind file on either side missing from the index, refuses with exit 3, names the files, cause and owner, and neither carries the check nor runs the tests; a Ting answer that failed or cannot be read refuses the same way. Unresolved references alone do not refuse: join records the largest unresolved count any answer reported as `unresolved` on the work-order record, sets `selection_incomplete` while it is above zero, and prints `selection incomplete WO: ccting left N references unresolved; the selected checks run and the zone's tests stay required`. Both fields reset on each join run and comparison. After four moving-zone tries join exits 7 (`KEPT_MOVING`), carries the last move's record and says to join again. A conflicted rebase exits 2 (`conflicted WO: resolve, test, join again`, or `moved WO: rebased onto zone/ZONE with conflicts; resolve, test, join again`, then each conflicted commit with its paths); these exits keep the folder. After a failed G4, `wo-cut ZONE WO` cuts the
    request again from the zone's newest commit.
    The record keeps each held security finding's `where` and text; a later join or folder removal holds and raises only findings not already held. A legacy timestamp-shaped `findings_held` raises instead of being silently discarded. A joined request whose replay rewrote its branch can be removed as joined when it shares history with the zone commit, each commit has a patch-equivalent there and it has no merge the zone lacks. A failed process lookup keeps an agent copy and names the reason. When a joined request's folder is missing or not its own work-tree top, uncontained work is checkpointed from `req/<zone>/<workspace>` in the team repository; an unreadable tip raises. Idle cleanup skips a folder that is not its own work-tree top.
    Before removing a folder, `forget_folder` never runs `ccting uninit`. It removes a Ting registration only for an unlinked folder registered exactly with its own index; otherwise it reports covering registrations left in place.
- **zit's folder handling (`bin/land_v55/cmd_zit.py`).** `codeteam-land <m> zit
  <zone>` does not remove joined request folders; use `folder-remove WO` for a folder kept after join.
  Each run detaches the zone folder's HEAD at the commit tested, and after its tests restores HEAD to `zone/<zone>` and refreshes the folder under the ZIT and change locks. A try refused by a held Wuji folders lock waits with the ZIT lock released before retrying. If restore is still refused after passing tests, zit exits 5 with `REFUSED`; the tests' pass is not taken back. If the zone moved during the run, another run starts at once on its new tip, printing `zit <zone>: the zone moved to <commit> during the run; the next run starts on it`. The last run's verdict and landing stand; a restore fault ends the runs.
- **`bin/land_v55/zone_folders.py` `zone_folders(codeteam, t, lanes) -> list[Path]`**: each lane's standing worktree (`lane_wt`), then on a v5.5 team each folder in `<root>/zwt`, sorted; loaded by path, given bin/codeteam's namespace.
- **Nested Rust landing roots.** Land recognizes a folder with no `Package.swift` of its own as nested under a Cargo package (`cargo_package`) when `package_of(..., manifests=("Cargo.toml",), at_root=True)` with the git index as `tracked` finds a folder above it inside the worktree (so a direct child with a git-tracked `pyproject.toml` is its own boundary, and no Cargo package is found through it), that folder is a real Cargo package (`is_cargo_package`: a virtual workspace is not one), the folder's path below it starts with `tests`, and it contains a descendant `.rs` file. This recognition does not require a matching test target. A changed file below such an owned folder makes the folder a changed root. An applicable `skip_tests` match on either the folder or its enclosing Cargo root leaves it out. Land selects the nested folder itself as the step, including when zone-tool finds no matching target; zone-tool then reports it empty. If the enclosing root is also selected, Land drops the nested step regardless of their order. Repository-test script planning ignores cargo legs.
- **Kinds in zit and G9 (D494, D495).** `codeteam-land <m> zit <zone>` (`zit_passes`) runs the zone's integration
  steps with `team_env(team, "integration")`, each zone root followed by its direct child package roots (`test_folders`, `kit_crates`): when a root has `Package.swift`, `Cargo.toml` or `pyproject.toml`, each direct child with a git-tracked one of those manifests is listed once in name order. Deeper and untracked children and already-listed roots are omitted; applicable `skip_tests` entries are omitted too. Each step names a folder that selects tests. Cargo and Swift package roots run themselves subject to the folder-kind rule. Each root is planned through zone-tool's `root_plan`, which supplies its legs, pytest words, whole-root decision and pytest files; repository-test planning also uses its pytest files. A symlinked root is planned under its real path. For other roots, the root runs when it has its own shell, script or scoped cargo leg or a pytest file selected by the group name; otherwise the planned leg folders run. Step paths and covered legs are resolved with zone-tool's `real_rel(path, rel)` and deduplicated across the zone; a symlink resolving outside the repository or a path whose resolution raises `OSError` keeps its original path. A root with no legs needs no additional resolution for step selection. With the kinds switch off, a test file in no kind folder counts in every group. Repository script steps come from zone-tool's plan, excluding `run.sh`, `conftest.py` and `__init__.py`; a script without a test name that holds a test function runs under pytest. The switch is `[env] CODETEAM_KINDS_BY_NAME` in the team manifest. This holds for a zone the manifest names, except that with the kinds switch on a lane with no `test` command whose owned tests lie loose, in none of its integration roots, gets one root run at class post instead (`zone_integration_steps`, `root_run_step`); while the unnamed zone (`orc`) gets its roots from `_unowned_roots` and no child roots are added; and G9's v5.5 validation (`validate-run` on the base's tip:
  `validate_one`, `check_at`, `run_land_check`) runs, in the default local tier, `codeteam-land <m> validate-suite`
  (`cmd_validate_suite`; on a ccjin team G9 runs ccjin, `ccjin_validate`, not `validate-suite`): the repo's `tests/integration` in group integration and `tests/validation` in group
  validation, side by side, each one `zone-tool test` step (`folder_at_once`) that runs every top-level `.py` and
  `.sh` script of the folder (not `conftest.py` or `__init__.py`) as its own process, at most `os.cpu_count()` at a time; no zone's `make zone-test-one`
  runs. Both read the team manifest's `[env]` (a remote tier is passed only the switch), so with its
  `CODETEAM_KINDS_BY_NAME=1` (the D494 runner, D495's per-team switch, off by default) zone-tool's test-one
  runs only the tests named integration in each zone root for zit, and an unnamed test is a ZUT
  and does not run; with the switch off each selected zone root's whole folder runs in that group, except a root named for another kind, which runs only in its own. zit has no
  selector of its own; `validate-suite --only NAME` (repeat the flag) runs only the named steps, for G9's one rerun of
  a failed test (a name that is no step is printed as `validate-suite: no step named NAME`, exit 1, before anything
  runs). `run_land_check` and `check_at` take optional `suite` (in place of the tier's) and `log`; land-check writes
  its log to `$HOME/land-check-logs/${LAND_LOG:-<commit>}.log` on the tier's machine, so a rerun keeps C's log. G9's
  steps use no kinds filter: they run pytest or the script directly, not through test-one.
  Not covered (D495): a lane's own `test` command, a product Makefile's own test-one, a tier's own configured suite.
- **ccjin teams at G4 and the landing (SPEC-tatertot-stage5 2, 5.1, 5.4).** An integer `[land] jin` selects ccjin when it is `2` and disables it for any other integer. If `jin` is not an integer (including a boolean), a list or tuple `[land] root_files` containing `jin.toml` selects ccjin. On a selected team:
  - **G4** (`codeteam-land <m> zit <zone>`) (`ccjin_zit`) runs `ccjin run <id>...` in the zone folder, with the team's integration environment, naming the zone's own zone-level checks by id: a lane whose manifest entry has `jin_checks`, whatever its path, runs its `jin_checks.zone` ids; a folder zone runs the zone-level checks of the `jin.toml` files at or under its own folder (`own_check_ids`: in the order of their folder-relative paths, file order within each; dot-directories and the folders of the zones nested in it are not walked). A zone at `.` is a folder zone only when it has no lane record and every lane has its own folder (a glob, or a path other than `.`); any other zone at `.` is named by ids (`own_checks_scope`). After the
    pass, under the ZIT lock, it captures the receipts file set under `validation/jin/` (new, changed and removed
    files, untracked ones included; never from `git diff`), reads the tested zone tip and the left-out paths with git and commits the receipts `receipts: G4` on the zone
    through `ccwuji commit-files` (`commit_receipts`). Any other difference is
    listed by path in the G4 record; it never refuses. A G4 row (zone, tested commit, ccjin exit, receipts commit,
    paths left out) goes in landed.log, on a fail too (receipts null). Jin-backed ZIT rows also record `zit` as `zone/<zone>`, `commit`, `result_ids`, `exit`, and `passed` (true only on exit 0). Docs cleanup and standing-pass checks require `passed` to be exactly true; older rows without it do not pass. G4 passes only on ccjin exit 0: exit 2, exit 4 and any other exit fail
    (exit 3). When the zone has no zone-level check id and holds no test file, G4 prints `zit <zone>: no zone tests`,
    passes and never calls `ccjin run` (no `ccjin status` is asked). With a test file and no zone check it fails with
    `zit <zone>: FAIL: holds test file <first> and selects no zone check; the zone needs a zone check for its tests`
    (G4 row ccjin 8), likewise with no ccjin run or status call. Without ccjin, G4 has selected nothing when it builds
    no zone-test step or every step record says NO TESTS, and then passes only when the zone holds no test file. orc's
    ids come from `orchestrator_jin_checks.zone`, its files from `orchestrator_owns`. Could-not-start
    (a folder lacking a root file the repo has or the lane's `jin.toml` the repo has, a check file that cannot be read or parsed, or ccjin not found) prints one
    `could not start` line each and fails with result 127 (exit 3). A run that exits neither 0 nor 1 also prints a `could not start` line naming the exit and fails with that exit code (exit 3).
  - G6 to G9 are built below; the records gain `g6`, `g8`, `g7_no_checks` and `g7_receipts`, and G7 commits `receipts: G7` with the held G9 set.
  - **G6** records `ccjin proven <squash> --json` per check: kind, level, verdict and receipt id.
  - **G7** runs one step chosen by cover, whatever form the lanes take: with `ccjin --version` 0.4.0 or later, `ccjin run --level integration <the batch's changed files that exist in the integration folder, then the ids, from `ccjin checks --json`, of the integration checks whose covers take in a path the batch deleted or are empty>` (`ccjin run --level integration .` when that answer cannot be read); otherwise `ccjin run --level integration .`. When `ccjin status --level integration <the same selectors> --json` lists no check and no problem, nothing runs, `G7: no integration check covers this batch, nothing runs` is printed, and `g7_no_checks` lists the reached zones (else `[]`; written only when the landing reaches paths). A status answer that cannot be read keeps the step, which then fails. It then makes one receipts-only commit
    on integration before G8, taking any waiting G9 file set with it.
  - **G8** records `ccjin proven <integration> --json` check by check, and publishes whatever it says.
  - **G9** (`ccjin_validate`) on a local tier runs in the tier's clone at the commit `ccjin run --level integration`, then `ccjin run --level validation` (`ccjin_validation_runs`), each path-less, with its own level's `CODETEAM_TEST_GROUP`, and only when `ccjin status --level <level> --json` lists a check or a problem (else that level is recorded as `no checks`, which is not a failure); both levels' status is asked before anything runs. Any run that exits other than 0 makes the result `fail`; a status answer that cannot be read, or ccjin not found, makes it `error` and nothing is held. It holds the run's receipts file set outside the integration folder for the next G7 commit. On a remote tier it runs the tier's own suite and keeps no receipts and no `ccjin` runs.
  - `codeteam-land finding` takes `--receipt ID` or `none`, and the row's `receipt` field exists only on a ccjin team; the findings count counts each kind.
  - At G7 and G9, a level whose `ccjin status` lists no check and no problem runs nothing; the
    record says so, and it is never a failure.
  - The `.test-record` and `zone-test-commits.jsonl` writes and the
    `uncommitted(except_records)` exception do not apply. Every other team works as above.
- **`[land] zit_skip`** (`zit_passes`, `_unowned_roots`) is a list of globs. The ZIT of a zone the manifest does not name (`orc`,
  which tests the unowned test roots) leaves out each unowned root a glob matches, and everything below it (vendored code). It
  leaves out the integration and validation test folders whether or not the key is set; unset, it leaves nothing else out. Of the roots left, an unowned root gets a step only when zone-tool plans an integration run for it (Kinds in zit and G9).
- **Finding kinds** gain `convention` (after `comment`, before `other`), for a breach of a code convention.

Tests: unit `tests/unit/land-v55-published_change.py`, `tests/unit/land-v55-record_fixes.py`, `tests/unit/land-v55-close_fixes.py`, `tests/unit/land-v55-ask_review.py`, `tests/unit/land-v55-cmd_squash.py`, `tests/unit/land-v55-publish_landing.py`, `tests/unit/land-v55-change_finding.py`, `tests/unit/land-v55-rekind_finding.py`, `tests/unit/land-v55-change_reviewed.py`, `tests/unit/land-v55-change_layer_changes.py`, `tests/unit/land-v55-manifest_at.py`, `tests/unit/land-v55-cmd_layers.py`, `tests/unit/land-v55-review-commands.py`, `tests/unit/land-v55-findings-characterization.py`, `tests/unit/land-v55-validation-text.py`, `tests/unit/land-v55-drop_fixes.py`, `tests/unit/land-v55-squash-withdraw.py`, `tests/unit/land-v55-zit-slow-tests.py`, `tests/unit/land-v55-slow-fixes.py`, `tests/unit/land-slow-tests-request.py`, `tests/unit/land-v55-landing_list.py`, `tests/unit/land-v55-g7_commands.py`, `tests/unit/land-v55-code_read_docs.py`, `tests/unit/land-v55-doc_fix_crew_docs.py`, `tests/unit/land-v55-doc_fix_crew_refusal.py`, `tests/unit/land-doc-fix-code-read.py`, `tests/unit/land-stage3-doc-fix-refusals.py`, `tests/unit/land-v55-g7_slow_tests.py`, `tests/unit/land-v55-finding_counts.py`, `tests/unit/land-v55-sent_back_records.py`, `tests/unit/land-v55-sent_back_record.py`, `tests/unit/land-v55-sent-back-open.py`, `tests/unit/land-v55-send-back.py`, `tests/unit/land-v55-cmd_findings_count.py`, `tests/unit/land-v55-security_fix_forward.py`, `tests/unit/land-stage3-security.py`, `tests/unit/land-v55-batch_queue.py`, `tests/unit/land-v55-land_batch.py`, `tests/unit/land-v55-landing_members.py`, `tests/unit/land-v55-wait_for_verdict.py`, `tests/unit/land-v55-reset_batch.py`, `tests/unit/land-v55-fail_batch.py`, `tests/unit/land-v55-unowned_failure.py`, `tests/unit/land-v55-publish_batch.py`, `tests/unit/land-v55-batch-commands.py`, `tests/unit/land-v55-function_ranges.py`, `tests/unit/land-v55-failing_test_callees.py`, `tests/unit/land-v55-squash_hunks.py`, `tests/unit/land-v55-record_tool_findings.py`, `tests/unit/land-v55-check_slot_steps.py`, `tests/unit/land-v55-cmd_tool_check.py`, `tests/unit/land-v55-kept_approval.py`, `tests/unit/land-v55-report_moved_zone.py`, `tests/unit/land-v55-keep_moved_approval.py`, `tests/unit/land-v55-check_landing_approval.py`, `tests/unit/land-v55-rerecord_approval.py`, `tests/unit/land-v55-save_approval.py`, `tests/unit/land-v55-save_kept_approval.py`, `tests/unit/land-v55-approval_record.py`, `tests/unit/land-v55-cmd_approve.py`, `tests/unit/land-v55-index_root.py`, `tests/unit/land-v55-append_load_log.py`, `tests/unit/land-v55-changed_since.py`, `tests/unit/land-v55-load_average.py`, `tests/unit/land-v55-load_fix_request.py`, `tests/unit/land-v55-load_history.py`, `tests/unit/land-v55-load_log_rows.py`, `tests/unit/land-v55-rerun_alone.py`, `tests/unit/land-v55-skip_validation.py`, `tests/unit/land-v55-sort_failures.py`, `tests/unit/land-v55-touches_test.py`, `tests/unit/land-v55-unchanged_since_pass.py`, `tests/unit/land-v55-validation-load-loop.py`; integration `zone/tests/integration/test_kinds_zit_validation.py`, `zone/tests/integration/land-v55-close-fixes-leftover.py`, `zone/tests/integration/land-v55-landing.py`, `zone/tests/integration/land-v55-g7-slow-tests.py`, `zone/tests/integration/test_land_v55_g7_code_read_docs.py`, `zone/tests/integration/test_land_v55_findings_count.py`, `zone/tests/integration/test_land_v55_sent_back_rounds.py`, `zone/tests/integration/test_land_v55_cmd_findings_count.py`, `zone/tests/integration/test_land_v55_send_back_history.py`, `zone/tests/integration/test_land_v55_sent_back_open_rounds.py`, `zone/tests/integration/test_land_v55_sent_back_records_rounds.py`, `zone/tests/integration/test_land_stage3_security_fix_forward.py`, `zone/tests/integration/test_land_v55_batch.py`, `zone/tests/integration/test_land_v55_function_ranges_index.py`, `zone/tests/integration/test_land_v55_change_layer_changes.py`, `zone/tests/integration/test_land_v55_tool_findings.py`, `zone/tests/integration/test_land_v55_g7_tool_check.py`, `zone/tests/integration/test_land_v55_tool_cctao_check_run.py`, `zone/tests/integration/test_land_v55_tool_check_key.py`, `zone/tests/integration/test_land_v55_kong_fix_real.py`, `zone/tests/integration/land-v55-keep-moved-approval.py`, `zone/tests/integration/land-v55-approval-keep-composed.py`, `zone/tests/integration/test_land_v55_index_root_fs.py`, `zone/tests/integration/test_land_v55_unowned_failure_callees.py`, `zone/tests/integration/test_land_v55_g7_fix_forward.py`, `zone/tests/integration/test_land_v55_g7_check_folders.py`, `zone/tests/integration/test_land_v55_g7_owner_tie.py`, `zone/tests/integration/land-v55-sets-stage12.py`, `zone/tests/integration/land-v55-sets-g4.py`, `zone/tests/integration/land-v55-sets-g5-origin.py`, `zone/tests/integration/land-v55-sets-landing.py`, `zone/tests/integration/land-v55-sets-skip.py`, `zone/tests/integration/land-v55-publish-recheck.py`.
