# The build queue (settled S-16, REQUEST #1189)

Spec: `design/Designer-Codeteam/specs/SPEC-build-queue-2026-11-03.md`. The interface (job file, verbs, exit codes,
environment knobs) is in `INTERFACE.md`; this file says what the queue is, how to install it, which choices were made
without Bob, and what the acceptance runs showed.

## What it is

One runner, `bin/codeteam-buildq`, decides which build or test starts. Every `make zone-test`, `make zone-test-one`
(through `zone-tool job submit`) and every gated `swift`, `cargo` or `xcodebuild` call (through `bin/codeteam-slot`) is a
job file in `run/queue/`. A submitter gets a ticket at once and waits in bounded steps, so a shell command's time limit
never covers time in the queue. The runner starts a run job as a detached `zone-tool test` (own session, `nice 5`, the
submitter's environment, its output to `Q/<ticket>.log`), and marks a slot job `running` so the waiting `codeteam-slot`
execs its tool.

- **Budget.** CPU units, 6 by default. A job's cost is its expected CPU share (cpu seconds over wall seconds of its last
  5 runs, 1 to the budget; 1 with no history, 4 for a `full` job; `slot_cost` (1) for a slot job).
- **Classes**, in start order: `full` (guaranteed 1, ceiling 1), `post` (1, 2), `pre` (1, 2), `dev` (1, no ceiling). A job
  may start when its class is under its guaranteed share, or when the budget has room for its cost plus what the other
  classes' waiting jobs reserve, and its class is under its ceiling. Inside a class the next job is the oldest of the team
  whose last start in that class is least recent (round-robin by team).
- **Guards.** Over `load_max` (1-minute load; default 2 x CPU count, 36 here) only `full` and `post` start, and only under
  their guaranteed share. Over `swap_max` (0.9) no `dev` job starts. A job whose worktree is still being warmed (its
  `codeteam-warm.lock` is flock-held) is skipped until the warm ends.
- **Restart.** The runner settles every job from the files alone: its own children by `Popen.poll`, adopted ones by pid and
  the record's mtime. A run job (its own child or an adopted one) whose process is gone without a fresh record, newer
  than `record_mtime`, is `broken` ("process gone without a fresh record"), whatever its exit code; none runs twice. The
  one exception is a job `zone-test` answered from an existing record (choice 27): `done`, `answered: true`.
- **The environment.** A queued run job carries the submitter's whole environment (`env`). The runner starts the child
  with it and removes the key in the same write that marks the job `running`; every later state has no `env`.
- **One read per decision.** A decision lists and reads Q once and updates that snapshot as it writes (choice 28).
- **Fallback.** The queue never fails a build; each client falls back on exactly these, with one line on stderr:
  - `codeteam-slot`: any exception on the queue path; no runner (none alive after `CODETEAM_BUILDQ_START_WAIT`); a
    heartbeat older than `CODETEAM_BUILDQ_STALE` (60 s) while its job is still queued. It marks its job `running` with
    `fallback: true` (only while it is still `queued`) and execs the tool.
  - `zone-tool job submit`: the same three, and the stale heartbeat counts during `--wait` too, while the job is still
    queued. It marks its job `running` with `fallback: true` and `record_mtime` (only while still `queued`) and runs
    `zone-tool test` in-process. A job the runner already started is not run again: submit carries on as a wait.
  - `zone-tool job wait`: never runs the test. It starts a runner that is gone, and on a stale heartbeat prints
    `WAITING: the runner is not responding (last beat N s ago)` and exits 4.
- **Why a job waits.** The runner writes `hold` into every queued job file at each decision: `"warm"` (its worktree's
  warm lock is held), `"load"` or `"swap"` (the guard holds its class), or null; null once the job is not queued.
  `job wait` adds `, held: <hold>` to its WAITING line, and `codeteam-slot` says once that the worktree is being warmed.
- **Starting the runner.** `zone-tool` and `codeteam-slot` start it through a double fork (a shell that backgrounds it and
  exits at once), so the runner is a child of launchd (parent pid 1), never of a client: a tree kill of a build or of a
  submit, or a shell timeout, never reaches it. The runner also never signals itself or its ancestors (choice 22).

Files: Q is `run/queue/` (0700, excluded from Time Machine when it is created, choice 26); `run/queue.toml` (config, read at every decision), `run/queue-runner.json` (the runner's
heartbeat and state), `run/queue-history.jsonl`, `run/slot-timeout`, `run/buildq.log`.

## Install (Bob, not run here)

The plist `share/codeteam-buildq.plist` keeps a runner in standby for launchd (`--standby`: it waits for the runner lock,
so it never fights a runner that `zone-tool` or `codeteam-slot` started, and takes over when that one dies). Its paths are
absolute under `/Users/bob/devlop/codeteam`. After the promote:

    cp /Users/bob/devlop/codeteam/share/codeteam-buildq.plist ~/Library/LaunchAgents/com.codeteam.buildq.plist
    launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.codeteam.buildq.plist

Remove with `launchctl bootout gui/$(id -u)/com.codeteam.buildq`. Without it the queue still works: the first submit starts
a runner (double fork, so its parent is launchd; cwd `/`; log `run/buildq.log`), and a waiter finding it dead starts another.

**Before the promote, Orc must tune `run/queue.toml`.** The Mac ran at load 40 to 70 today (50 to 76 during the acceptance
runs below); the default `load_max` of 36 would hold every `dev` and `pre` start, with nothing running at all (choice 11).
Set `load_max` to what this Mac is meant to carry (the spec's 2 x cores is 36; today's normal load is above it), and copy
nothing else: `run/slot-timeout` stays where it is, because Q's parent is `run`. `reap_slots` in `bin/codeteam` goes inert
with the slot files; the runner enforces the same file (choice 14).

## Choices made without Bob

Each says what was chosen and the options not taken. (`v2/DECISIONS.md` is v2's file; zone's choices are recorded here.)

1. **Where things live.** Q is `$CODETEAM_QUEUE_DIR`, else `<codeteam>/run/queue`; the config is `$CODETEAM_QUEUE_CONF`,
   else `Q/../queue.toml`, read at every decision, a missing or unreadable file meaning defaults; the knobs are
   `CODETEAM_BUILDQ_TICK`, `_IDLE_EXIT`, `_LOAD_FILE`, `_START_WAIT`, `_STALE`, `CODETEAM_BUILDQ`, `CODETEAM_BUILD_BUDGET`
   (list in `INTERFACE.md`). Tests and acceptance runs set the queue folder and the runner's idle exit, so no test touches
   the live queue. Not taken: a fixed path (a test could write the live queue), config inside Q (a job reader would see
   it), a restart to re-read the config (the spec says tuned without a restart).
2. **The runner's state is `Q/../queue-runner.json`, not a file in Q.** Then every `Q/*.json` is a job and a reader needs
   only the rule "skip names starting with `.`". Not taken: `Q/.runner.json` (a dot-file the deck would have to know), a
   field in each job file.
3. **Files in Q are 0600, Q is 0700.** A queued run job holds the submitter's whole environment (any credentials in it
   too); choice 26 shortens how long, and keeps it out of backups. Not taken:
   0644 (any local user could read the sessions' environments), storing only the variables the job needs (the spec says
   the submitter's environment: TMPDIR, CARGO_TARGET_DIR, RUSTC_WRAPPER and the rest).
4. **Fallback is a compare-and-swap.** A submitter or `codeteam-slot` that cannot get a runner marks its job `running`
   with `fallback: true` under `Q/.lock` only while the state is still `queued`. If the runner marked it first, the job is
   the runner's (`codeteam-slot` execs as its granted turn; `submit` carries on as a wait), so one job never runs twice. Not
   taken: running the test regardless (possible double run), deleting the job file (the deck would lose the run).
5. **Nested submit runs in-process.** With `CODETEAM_BUILDQ_TICKET` set (inside a running job), `zone-tool job submit`
   runs `zone-tool test` directly: no job file, no runner, as today. Not taken: queueing from inside a job (a job holding a
   share would wait for a share, and deadlock at a budget of 1).
6. **`submit --wait` exits 1 for any failing test**, 0 for a pass, 4 waiting, 3 broken. `job wait` keeps 0, 4, 3 (a FAIL
   there is still 0, the record says FAIL). Not taken: passing the test's own exit code through (a test exiting 3 or 4 would
   read as broken or waiting to a script).
7. **`ZONE_JOB_WAIT` is `auto`, and 0 waits until done.** `zone-tool` reads `--wait auto` as the session's own shell limit
   minus a minute: `BASH_DEFAULT_TIMEOUT_MS` / 1000 - 60 when that variable is set (codeteam sessions set 1800000, so
   1740 s), never under 30 s; when it is not set, 100 s (Claude Code's default shell limit is 120 s). make then fails with
   `WAITING: zone-tool job wait <ticket>` (zone-tool's exit 4; make reports "Error 4") before the shell is cut off. Gates
   and scripts pass 0. Not taken: a fixed 100 (a codeteam session can wait 29 minutes in one call, so agents would make
   needless round trips), a fixed 1740 (a shell with the default limit would be cut off), 540 s (the `job wait` default; over
   the default limit), no wait at all (agents would always need a second call).
8. **A full class takes its guaranteed share at once.** The spec says "at the next finish"; the tests assume, and the runner
   does, that a class under its guaranteed share starts its next job as soon as it is submitted, even when the budget is
   over-committed. That satisfies the spec's wording (it starts no later than the next finish) and is what makes `post`
   and `full` unaffected by a pile of `dev` jobs. Not taken: waiting for a finish (the guarantee would depend on timing).
9. **`reserved_for_others`.** A borrowed start must leave room for what other classes need: the sum, over the other
   classes that have a startable queued job and are under their guaranteed share, of the cost of that class's next job.
   Only startable classes count (not one held by load, swap or a warm), so a held class does not freeze the others.
   Not taken: reserving every class's guaranteed share always (the spec says an idle share lends), reserving nothing (a
   borrowed start could starve a guaranteed one).
10. **Guaranteed starts may take `used` over the budget**, and `job status` shows it. Not taken: refusing a guaranteed start
    that does not fit (a `full` job costing 4 would never start while 3 dev jobs run). A `full` job with no history costs 4
    even when the budget is smaller; history costs are clamped to 1 to the budget, wall is at least 1 s.
11. **The load guard holds as the spec says, even with nothing running.** Over `load_max` a `dev` or `pre` job waits, and
    so does a borrowed `full` or `post` start, with no "progress" rule. Not taken: letting one job start when nothing runs
    (it would void the guard on a Mac that is busy with other things, which is exactly when it matters). The cost: at the
    default `load_max` of 36 and today's load of 40 to 70, `dev` jobs would wait until the load falls; Orc tunes
    `run/queue.toml` before the promote (see Install). `full` and `post` under their guaranteed share are not held (R-6
    below ran at load 75 with `load_hold` true).
12. **A warm in progress holds only its own job, and the class goes on.** A queued job whose `warm_lock` is flock-held is
    skipped; the class's next startable job is offered instead. Not taken: holding the whole class behind one worktree's
    warm. Inside a class a next job that does not fit the budget still waits (no backfill by smaller jobs: a big job is not
    starved by a stream of small ones).
13. **`slot_cost` is 1.** A build through `codeteam-slot` has no history (its key is `slot <tool>`), and the spec says a job
    with no record costs 1. With budget 6 and `CODETEAM_JOBS_PER_SLOT` 4, six concurrent builds run up to 24 compiler jobs,
    against 16 with four slots. Not taken: a cost of 1.5 (matches the 16 compiler jobs of four slots; a guess with nothing behind it).
    Tunable in `queue.toml`.
14. **The runner enforces the slot timeout.** `bin/codeteam`'s `reap_slots` reads slot files that no longer exist. The
    runner reads `Q/../slot-timeout` (the same file, the same format: line 1 seconds, further lines path prefixes, `#`
    lines ignored) and stops a running slot job that is older, any word of whose command begins with `test` (`test`,
    `test-without-building`, `tests/x`, as `reap_slots`' `" test" in " " + cmd` matched) and, when prefixes are
    given, whose worktree or command names one: SIGTERM to the pid and its descendants, SIGKILL 10 s later on a later
    decision (the runner never sleeps for it), reason `over slot-timeout`, never touching the runner itself (choice 22).
    `reap_slots` stays in `bin/codeteam` (cli's file) and does nothing. Not taken: editing `bin/codeteam` (not this
    lane's file).
15. **Stuck pids are marked, not killed.** An adopted run job older than its `--timeout` plus 900 s is `broken` ("over its
    timeout"); a running slot job whose pid is alive but whose command no longer contains its tool is `done`. Not taken:
    killing the pid (after a restart the pid could belong to another process).
16. **The runner writes `position`** (1-based place among the queued jobs of the same class, in start order; null once not
    queued) into every queued job file at each decision; `wait`, `status` and `codeteam-slot` read it. Not taken: each
    reader recomputing the order (round-robin by team is the runner's rule, a second copy could disagree).
17. **The runner lock is retried for 0.5 s.** Clients probe `Q/.runner.lock` with a brief non-blocking flock to see whether a
    runner is alive; a runner starting during a probe would see the lock held and exit, leaving none. A real runner holds it
    for its whole life, so 0.5 s tells the two apart. Not taken: a blocking wait (a second runner would pile up).
18. **`--standby`.** The launchd copy blocks on the lock instead of exiting, so it takes over from a submitter-started
    runner that dies, and launchd's KeepAlive never loops. Not taken: KeepAlive on a runner that exits 0 when another holds
    the lock (launchd would restart it in a tight loop).
19. **A fault in a decision does not stop the runner.** It prints the traceback once to stderr (`run/buildq.log`) and
    tries again; the heartbeat is not written, so after 60 s a `codeteam-slot` or a `submit` whose job is still queued sees a stale runner and runs its work itself (choice 25), and `job wait` reports it.
    Not taken: exiting (a persistent fault would restart-loop under launchd).
20. **The runner alone prices a job.** `zone-tool job submit` and `codeteam-slot` write `cost` as null, and the
    runner sets it the first time it sees the job queued (history median for run jobs, `slot_cost` for slot jobs)
    and keeps it. Not chosen: a provisional cost written at submit, which the runner would never replace, so run
    jobs would never be priced from `queue-history.jsonl`.
21. **The runner is never a descendant of a client (R1).** `zone-tool` and `codeteam-slot` start it with
    `/bin/sh -c '"$@" </dev/null >>"$LOG" 2>&1 &'` in its own session and wait for that shell, which exits at once, so
    the runner's parent is launchd (pid 1) before the client goes on. Not taken: a plain detached `Popen` (the runner is
    then a child of the client; a build's tree kill, such as the slot timeout of choice 14 on a `swift test` that
    started it, or a shell timeout of the session, killed the runner and every job it had started).
22. **The runner's tree kill never reaches itself (R2).** `kill_tree` skips the runner's own pid and its ancestors and
    does not descend through the runner, whatever the job's tree looks like; the job's own pid is signaled even when it
    is the runner's ancestor (it is the process being stopped, and a signal to a parent does not reach its children).
    `zone/tests/buildq-restart.sh` check 17 starts a runner as a child of a timed-out build and shows the build stop, the
    runner live and another job finish done. Not taken: trusting the double fork alone (a runner started by an older
    client, or by hand from a build's shell, can still be below a build), refusing to time out a build that is an
    ancestor of the runner (it would never stop).
23. **`hold` (R3).** The runner writes why a queued job is not starting (`warm`, `load`, `swap`, null) into the job file at
    each decision, so `job wait` and `codeteam-slot` show it without recomputing the guards. A full or post job under its
    guaranteed share is never held by load. Not taken: readers probing the warm lock and reading the load themselves (a
    second copy of the rules, and the lock probe is the runner's alone).
24. **A malformed config or job file never stops the runner (R5).** `queue.toml` is read key by key: a wrong-typed
    value (`budget = "x"`, `classes = 3`, `load_max = [1]`), a non-finite number, or bad TOML gives that key its default.
    A job file that is not JSON or lacks a key the runner indexes (`ticket`, `kind`, `class`, `state`, `key`, `command`,
    `submitted`, and for a run job `tool`, `env`, `record`) is skipped and left as it is. Not taken: refusing to run until
    the file is fixed (a typo in a config would stop every build), deleting an unreadable job (it may be a submitter's
    job being written by a newer client).
25. **A waiting `submit --wait` falls back on a hung runner (R6).** A heartbeat older than `CODETEAM_BUILDQ_STALE` while
    the lock is still held and the job is still `queued` makes `submit` run the test itself (the compare-and-swap of
    choice 4), so a hung runner cannot hold a `make zone-test` for good. `job wait` alone does not run tests: it reports
    `WAITING: the runner is not responding (last beat N s ago)`, exit 4, and the agent decides. Not taken: `job wait`
    running the test (a wait that starts a build the submitter did not ask for), no fallback while waiting (a hung runner
    would hold every waiting `make`).
26. **The submitter's environment lives only while the job is queued, and Q is kept out of Time Machine (Kong F-1).** The
    job file holds `env` so the runner can start the child with it; the runner removes the key in the write that marks the
    job `running` (run and slot), on `done` and on `broken`, and from any non-queued job it finds with one; `zone-tool`
    and `codeteam-slot` remove it in their fallback. The key is absent, not `{}`, and the runner's `well_formed` needs it
    only while queued, so an adopted running job never needs it. The child's env is read from the snapshot before that
    write. Whoever creates Q runs `tmutil addexclusion <Q>` once (the sticky form: no `-p`, no sudo; 2 s cap; found on PATH;
    any failure is one stderr line, `<tool>: could not exclude <Q> from Time Machine (<why>)`, each writer printing its own
    name (`codeteam-buildq`, `zone-tool`, `codeteam-slot`), and nothing else);
    an existing Q is not touched again, and only Q is excluded, not `run/`. Not taken: keeping `env` for the log's sake
    (the record and the log hold what a reader needs; environments are credentials), a separate 0600 file per job for the
    environment (a second file to write atomically and to clean up, the same exposure while the job is queued), `tmutil`
    with `-p` or sudo (a fixed-path exclusion needs root and breaks when `run/` moves), excluding on every start (a
    process spawn per decision), letting a failed `tmutil` fail the build (a backup setting is not a reason to lose a build).
27. **A job answered from an existing record is `done`, and the runner knows from its log (Kong F-5).** A run job whose
    process is gone without a fresh record is `broken` ("process gone without a fresh record"), own child or adopted, and
    its exit code does not rescue it: a process that wrote no record has not run the test. The exception is `zone-tool
    test --cached` or `--single` answering from a record that exists (it writes nothing, so the record is older than
    `record_mtime`; a scope hit rewrites it, so it is fresh). `zone-tool test` prints
    `zone-test: <PASS|FAIL|TIMEOUT> at HH:MM already recorded ...` as the first line of the job's log, or the second when
    `--single` first printed `zone-test: a run is already going in this worktree; waiting for its result`. The runner reads
    only those leading lines (the same words later in the log are the test's own output, or a nested
    `zone-tool job submit --cached` running in-process, and would turn a crashed run with an older PASS record into a false
    pass), checks them before it looks at freshness, and trusts the line only when the record exists and says PASS or FAIL.
    The job is then `done`
    with the record's `result` and `exit`, `answered: true`, and no history line (nothing ran, so its CPU and wall are not
    a sample). Not taken: a new field in the record that `zone-tool test` writes (the record is `zone-tool`'s, a second
    writer of a contract between the two tools), done for any exit 0 without a record (a crash before the record would
    look like a pass), reading the record's `time` (an old record's time cannot tell a hit from a stale one).
28. **A decision reads Q once (Kong risk 1).** The runner lists and reads every job file once per decision into a
    snapshot, and every write it makes (a settle, a start, a pid, a cost, a stop, a forecast, a prune) updates the
    snapshot in place with the job as written, so prune, settle, start and forecast do not each re-read Q. A write that
    finds the job gone or no longer queued (a submitter took it) re-reads that one file and the snapshot takes what is there,
    so the start loop cannot offer the same job again. A job submitted during a decision waits for the next tick. The
    behaviour is unchanged; the table below is the cost. Not taken: a cache across decisions keyed on each file's mtime (a
    stat per file per decision is most of a read, and a stale entry is a wrong decision), a notification from submitters
    (a new channel, and a lost one stalls the queue).

### One read per decision: timing

One `codeteam-buildq --once` decision on a scratch queue of N finished slot job files (finished just now, so prune keeps
them), under `env -i` with a stub `tmutil` on PATH, before (the runner at HEAD 2c93094, which listed and read Q again in each phase)
and after, three runs each in a row. Load is `uptime`'s 1-minute figure at the start of the measurement. Driver
`scratchpad/k5/time.py`, runs in `scratchpad/k5/before.txt` and `after.txt`.

| files | before (s) | load | after (s) | load |
|---|---|---|---|---|
| 0 | 0.24, 0.11, 0.12 | 34.5 | 0.37, 0.13, 0.10 | 32.7 |
| 1000 | 0.51, 0.62, 0.75 | 34.5 | 0.39, 0.24, 0.32 | 32.7 |
| 3000 | 1.97, 1.60, 1.44 | 33.9 | 0.67, 0.51, 0.60 | 32.1 |

At 3000 files a decision cost about 1.6 s before and about 0.6 s after (an earlier after run read 0.50, 0.28, 0.28 at load
32.3). Runs within a row vary with the machine's load; the first run of the 0-file rows includes a cold interpreter. The floor with no files is the interpreter's start.

## Acceptance (spec items 1 to 8)

Commits. Items 1 to 8 ran on 2026-11-03 from 15:01 to 15:23, after 3877d4a (14:47, the last of units A, B and C) and before 9294f53
(15:31, submit leaves cost to the runner) and 414e792 (15:57, the double fork and `hold`), so they ran on 3877d4a, with the
caveat that for items 1 to 7 9294f53's edit to `bin/zone-tool` (submit leaves `cost` null instead of presetting it) may already have
been in the working tree. Item 8's new run still shows every dev job at cost 1, the preset `zone-tool` wrote before that edit. Kong re-ran items 2 to 7 on exchange 8e65b86 (after 414e792) with these
drivers copied to its scratchpad, and they all passed (`exchange/Kong/ledger/reports/build-queue.md`, Part 2, Assessment 5);
items 1 and 8 were not re-run. The R-6 proof ran on eaf8c4d (below). Nothing was re-run for this section.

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
| 8 | Throughput no worse than the 4 slots | `a8.sh`: 30 recorded zone-test-one runs (`pick-records.py`: the newest 30 distinct keys starting `one ` with a wall time of 5 to 300 s, from `.test-record-*.json` under `~/devlop/team-*`, read-only; 363 CPU seconds over 2307 s of recorded wall time), each replayed by `burn.py <cpu> <wall>` (that CPU over that wall). Old: `bin/codeteam-slot` from e71f92f with a scratch `CODETEAM_SLOT_DIR` and a stub `cargo` that is the burner, 30 started at once. New: 30 `zone-tool job submit --class dev` at budget 6 | PASS. Old, 4 slots: **735 s**. New, budget 6: **495 s** (6 running at once at the peak; includes about 25 s spent submitting the 30). The new queue ran six at once because every dev job costs 1 (the minimum cost, and choice 20) | old: start 50.6, end 71.8; new: start 71.8, end 69.6 |

Caveats. The load guard was raised (`load_max = 100000`) in every run but item 5: the Mac's own load of 50 to 76 is above the
default 36 and would have held all `dev` starts (choice 11). Item 8's two runs were back to back on a Mac whose load rose
from 51 to 72 meanwhile, so the ratio (495 / 735 = 0.67, close to 4 / 6) is the slot count, not a precise throughput.
Item 8's new run submitted run jobs (`zone-tool job submit`), not slot jobs through the new `codeteam-slot`.

### R-6 proof: a gate through the queue (`docs/gate-change.md`, `bash scratchpad/acceptance/r6.sh`)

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
