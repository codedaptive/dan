# The build queue (settled S-16, REQUEST #1189)

Spec: `team-codeteam/design/Designer-Codeteam/specs/SPEC-build-queue-2026-11-03.md` (outside this repo). The interface (job file, verbs, exit codes,
environment knobs) is in `INTERFACE.md`; this file holds the lane's working notes: what the queue is and how to install it.

The decisions made without Bob are decisions 134-160 in v2/DECISIONS.md, and the acceptance results, the R-6 proof and the read-once timings are in v2/RESULTS.md (build queue).

## What it is

The throttle validates the core count and the *parsed* load, not the `sysctl` exit status. Its `awk` conversion can turn a nonnumeric load field into zero, so malformed output is not necessarily detected as such; an empty parsed value causes it to exit without renicing.

One runner, `bin/codeteam-buildq`, decides which build or test starts. Every `make zone-test`, `make zone-test-one`
(through `zone-tool job submit`) and every gated `swift`, `cargo` or `xcodebuild` call (through `bin/codeteam-slot`) is a
job file in `run/queue/`. A submitter gets a ticket at once and waits in bounded steps, so it can stop waiting while the
job remains queued or running. The runner starts a run job as a detached `zone-tool test` (own session, its class's nice: `land` 0, `full` 2, `pre` and `post` 5, `dev` 10, never below
the runner's own; the
submitter's environment, its output to `Q/<ticket>.log`), and marks a slot job `running` so the waiting `codeteam-slot`
execs `bin/buildq/slot/run_tool.py`, which runs its tool as a child (a gated `xcodebuild` under the silence
watch, see Known limit), records the tool's exit in the job file and ends the way the tool did.

A cargo call whose git top level is a request folder (`<team root>/wo/<zone>/<order>`, under a `team-*` root) runs
with `CARGO_INCREMENTAL=0`, whatever the team manifest's `[env]` says (SPEC-cargo-incremental 1.1-1.2).
`codeteam-slot` sets it in its cargo branch before any exec, so both a build a session runs there and a run job's
cargo get it. Any other tree, a zone folder included, keeps the value it was given.

The runner, slot client, watchdog and Xcode logic live under `lib/dan/buildq/`. The programs in `bin/` assemble their ports. The slot child scripts and the one-off incremental cleanup keep their executable paths under `bin/buildq/`.

`python3 -m buildq.watchdog.clear_incremental` is run once, by hand, from a checkout's `bin/` (SPEC-cargo-incremental
2). It is not part of the watchdog's pass. It removes the `cargo-target/<profile>/incremental` and
`cargo-target/<triple>/<profile>/incremental` folders in each Rust team's `jj-integration` and open request folders;
a Rust team is one with `[env] CODETEAM_CARGO_TARGET = "1"`. It skips any tree with a queued or running build, and
prints the bytes freed per folder and in total.

- **Budget.** CPU units, 6 by default. A job's cost is its expected CPU share (cpu seconds over wall seconds of its last
  5 runs, 1 to the budget; 1 with no history, 4 for a `full` job; `slot_cost` (1) for a slot job). Jobs started by the
  quick lane are not counted against it when the runner decides a start; the heartbeat's `used` still includes them.
- **Team guarantee** (decision 555 in v2/DECISIONS.md): ahead of the classes, a team with a startable job waiting and
  no job running (any class, run or slot) starts one job: the first class in start order with a startable job of that
  team, the oldest submitted there; when several teams qualify, the team whose job was submitted first goes first, and
  each starts in the same decision. It may take the budget over its figure, and the ceilings and reservation do not
  apply to it; it obeys the same holds as a class's next job (priced, not warm-held, not held by swap, and no running
  job in its worktree with the same port, per `share/codeteam_job_port.py`: the port is rust or swift for a zone test
  in a Cargo or Swift package (rust for a folder with `/rust`, swift for a missing worktree or folder), the folder for
  any other zone test; a repo job gets the port a zone test on its folder gets; every lane job shares one port,
  `lane tests`, so lane jobs take turns with each other but not with a zone test or repo job; a slot job's port is
  its key; and any other job's is `*` (the whole tree, matching every port)). Nothing is kept for a
  team with nothing waiting. A job's team is its `team` field, or else the first `team-` folder of its worktree; a job
  with neither is in the shared pool only. Such a start writes
  `guarantee: "team"` into the job file with its `running` mark.
- **Quick lane** (production D618, commit 87e7bb3; Bob 2026-11-22): after the team guarantee, while fewer than 4 (`QUICK_MAX`) jobs started
  by it are running, the oldest submitted queued job that takes seconds starts, outside the budget, the ceilings and the
  reservation. A job is quick when it is a cargo slot build (slot jobs keep no history), or a run job with at least 3
  recorded runs whose median wall time is under 60 s (`QUICK_WALL_S`). It obeys the same holds as the team guarantee.
  Such a start writes `guarantee: "quick"` into the job file with its `running` mark, and the shared pool does not
  count it among the running jobs.
- **A ccjin exit 4** (SPEC-build-job-exit §2 point 6, ADR 2017): a ccjin slot job that exits 4 goes back to `queued`
  with `front` and `ting_wait`; the runner starts no job carrying `ting_wait`. The client waits for Ting's index
  (`ccting status --json`) holding no slot, clears `ting_wait`, waits for its turn, runs once more and settles `done`
  with that run's exit. If the queue fails while it waits (a `Q/.lock` stall included) it settles `done` with exit 4;
  every write on that path is bounded by `CODETEAM_BUILDQ_LOCK_WAIT`. A ccjin run job whose first exit 4 ends its
  process goes back to `queued` with `front`, clearing `submitter`, `guarantee` and `repeated`; a second exit 4
  settles it as before. A `front` job starts first in its class order and in the team guarantee.
- **Merged slot jobs.** A slot submit that finds a live queued job of the same worktree, working folder and command writes no job: it
  waits on that job holding no slot and ends with its exit (an exit that is not a number ends it 1; a signal exit ends
  it by that signal). It submits afresh when that job never started or its owner died first. A running same build is
  still waited on and then run again. Each slot job a client writes carries `binary`, the real tool path it resolved.
- **Submitter gone** (SPEC-build-job-exit §1 point 5): a queued job whose submitter (`pid` for a slot job, `submitter`
  for a run job when present) is gone before it starts settles `broken`, "submitter gone before start", and never runs.
- **Classes**, in start order after the team guarantee and the quick lane (the shared pool): `land` (guaranteed 2, no ceiling), `full` (1, 1), `post` (1, 2), `pre` (1, 2), `dev` (1, no ceiling). A job
  may start when its class is under its guaranteed share, or when the budget has room for its cost plus what the other
  classes' waiting jobs reserve, and its class is under its ceiling. Inside a class the next job is the oldest of the team
  whose last start in that class is least recent (round-robin by team).
- **Guards.** Load never holds a start. Over `swap_max` (0.9) no `dev` job starts. A job whose worktree is still being
  warmed (its `codeteam-warm.lock` is held) is skipped until the warm ends.
- **Restart.** The runner settles every job from the job files and its own children (`Popen.poll`), adopted ones by pid
  (and the job's start stamp) and the record's mtime. A run job (its own child or an adopted one) whose process is gone without a fresh record, newer
  than `record_mtime`, is `broken` ("process gone without a fresh record"), whatever its exit code; none runs twice. A ccjin run job (its env's `CODETEAM_MANIFEST` names a manifest selecting ccjin: an integer `[land] jin` is `2`, or, when `jin` is not an integer, a list or tuple `[land] root_files` contains `jin.toml`) writes no test record, so the fresh-record rule does not apply to it: it settles by its process's exit (see "How a job ended"). The
  other exception to the fresh-record rule is a job `zone-test` answered from an existing record (decision 159 in v2/DECISIONS.md): `done`, `answered: true`.
  A run job stopped by the runner's hang backstop settles `broken` with its `hung:` reason when its process is gone.
- **Settling from the runner's memory.** A queued job whose write gave up waiting for `Q/.lock` is settled `broken` by
  the first decision that gets the lock, with a reason naming `Q/.lock`. A running run job whose process is over by
  then settles by the ordinary rules (a ccjin job by its exit, any other by its fresh record), with the `Q/.lock`
  reason where no fresh record settles it. A running slot job whose process is gone settles `broken` with that reason.
  A live one keeps running (the runner logs it) and settles by the ordinary rules when it ends.
  A job whose own work raised in `JOB_RAISES` (3) decisions running: a queued one is settled `broken` as never
  started, with the error in its reason; a running one waits until its process is over and then settles as a stalled
  one does, with the error as its reason where no fresh record settles it or settling it raises too; a done or broken
  one is left as it is. A running job that raised still counts for its tree, team and the budget, and sits out its own
  steps.
  Each decision first checks each job's `cost`, `started` and `finished` (numbers) and `team` and `worktree`
  (strings). A job that fails is kept in the decision's view with those fields None, and the raise is tied to it. With
  an unreadable team it starts nothing, and while it runs it counts for the team its worktree names, or for none. A job
  file whose `state` or `class` is not a string is skipped like any malformed file.
  A running job's process counts as gone when the runner's own child has exited. With no child, it counts as gone when
  its pid is None or not alive or, given the job's start (`submitted` for a slot job, `started` plus 1 s for a run job
  the runner started, none for a fallback job), a different process now holds that pid.
- **Hang backstop.** The runner judges a run job using the shared `CODETEAM_HANG_WINDOW` and `CODETEAM_HANG_CPU_PCT`
  settings from the job's submitted `env` only, the environment handed to the child; the runner's own environment
  does not supply missing settings. The runner requires both no growth in the job's log
  and tree CPU below the threshold over twice the configured window, giving zone-tool's own watchdog the first
  chance to write HUNG. Each ticket's watch starts at its first observation; a restart starts a fresh window.
  One process table is shared by the run jobs at each decision, excluding the runner and its subtree from CPU.
  A hung tree gets TERM, then KILL after 10 seconds on a later decision if still alive.
- **The environment.** A run job carries the submitter's whole environment (`env`) while it is queued or running; its
  env is `{}` once it settles (done or broken), and the runner empties settled records' env when it starts (D560). The runner
  starts the child with it (a stuck `Q/.lock` stops that clean at the write that gave up, and the runner serves on).
- **One read per decision.** A decision lists and reads Q once and updates that snapshot as it writes (decision 160 in v2/DECISIONS.md).
- **Fallback.** The queue never fails a build; each client falls back on exactly these, with one line on stderr:
  - `codeteam-slot`: any exception on the queue path; no runner (none alive after `CODETEAM_BUILDQ_START_WAIT`); a
    heartbeat older than `CODETEAM_BUILDQ_STALE` (60 s) while its job is still queued. It marks its job `running` with
    `fallback: true` (only while it is still `queued`) and execs `run_tool.py` on the job file it wrote, which runs the tool (`xcodebuild` under the silence watch) and
    records its exit, so the job ends `done`.
    The fallback never applies to `codeteam-slot --always`. An `--always` call runs its command at most once and never
    unqueued. Exit 7 means no completed run: its `ccdan slot:` line says either that the command did not start, or that
    it started and was stopped, so a retry is not known to be safe. A grant that arrives as the deadline passes exits 4
    and the call frees the slot at once. A held flag alone never grants a turn: only a verified running ticket does.
    It reads a blank `CODETEAM_BUILDQ_START_WAIT`, `CODETEAM_BUILDQ_TICK`, `CODETEAM_BUILDQ_STALE` or
    `CODETEAM_JOBS_PER_SLOT` as unset (the default); any other value it cannot read as a number is an error.
  - `zone-tool job submit`: the same three, and the stale heartbeat counts during `--wait` too, while the job is still
    queued. It marks its job `running` with `fallback: true` and `record_mtime` (only while still `queued` and no live
    running job holds its worktree and port, `tree_busy`; port `*` holds the whole tree) and runs `zone-tool test`
    in a detached child in its own session, with `CODETEAM_BUILDQ_TICKET` set to the job's ticket. A nested
    `codeteam-slot` build inherits a turn only when the ticket verifies a running job with a live holder whose
    recorded start time matches and who is the caller or an ancestor; stale, unrelated or reused-pid tickets
    take a new turn. A fallback run job's start bound is its recorded `started`, so a verified fallback job grants
    the inherited turn too. A `ccjin prove` started inside a zone fallback run runs in place when the fallback job is
    verified, like gated cargo and swift builds; `codeteam-slot --always` still queues under a fallback. A nested
    `job submit` runs in place; the job's pid becomes the child's, and the child marks the job `done` with its exit
    (a child that cannot start leaves the test to run in the
    client's own process). With no ticket (the queue failed) it runs at once. While the tree is busy,
    with `--wait` it prints `WAITING: the runner is not responding and a job is running in this worktree; waiting for it
    before running here` once and retries every `CODETEAM_BUILDQ_TICK` until the `--wait` limit (0: no limit), then
    prints where the job stands and exits 4; without `--wait` it prints `QUEUED: the runner is not responding and a job
    is running in this worktree; the job stays queued for the runner` once, then the ticket, and the job stays queued.
    A job the runner already started is not run again: with `--wait`, submit carries on as a wait.
  - `zone-tool job wait`: never runs the test. It starts a runner that is gone, and on a stale heartbeat prints
    `WAITING: the runner is not responding (last beat N s ago)` and exits 4.
- **Why a job waits.** The runner writes `hold` into every queued job file at each decision: `"warm"` (its worktree's
  warm lock is held), `"swap"` (the guard holds its class), or null; null once the job is not queued.
  `job wait` adds `, held: <hold>` to its WAITING line, and `codeteam-slot` says once that the worktree is being warmed.
- **The hold log.** For each job still queued after a decision's starts, the runner appends one JSON line to
  `run/buildq-holds.log` (beside the queue folder; the runner, which holds `Q/.runner.lock`, is its only writer) when
  the job's hold changes: `event`
  (`"hold"`), `time`, `ticket`, `hkey`, `worktree`, `hold`, `behind` and `value`. `hold` is the first that applies:
  `"swap"` (the guard holds its class; value the swap fraction), `"unpriced"` (no cost yet), `"warm"` (value the warm
  lock), `"tree"` (`behind` the running job holding its worktree and port; value its port), then the shared pool's
  `"ceiling"` (value `running` and `ceiling`) or `"budget"` (value `used`, the head's `cost` and `budget`), with
  `behind` the class head it waits behind when that is another job. A change is a new `hold` or `behind`; an unchanged
  hold, or one whose value alone moved, writes nothing more, and a job that leaves the queue and returns logs afresh.
  A queued job whose class is not one of `land`, `full`, `post`, `pre`, `dev` (`CODETEAM_SLOT_CLASS` takes any value) has no
  class head to be judged against and writes no line; nor does a job with no hold before the pool's whose class has no
  head, or whose class head the pool admits now (as when a warm lock frees between the starts and the log; the head
  starts when the pool next admits it). Either job is forgotten, so it logs afresh when a hold next applies. The
  runner reads each warm lock once, and each job's port once, per decision for these lines, so the heads and holds
  come from one snapshot.
  The line is separate from the job file's `hold` field, which it does not change. A restart appends after the lines
  already there. At its first decision and then at most once an hour, the runner rewrites the file keeping a line
  while its ticket is still one of the runner's jobs (its job file is kept), or while the line is within
  `retention_hours`, whichever is longer. A line that is not a JSON object is dropped, and so is one with no numeric
  `time` whose ticket is not one of the runner's jobs. The rewrite goes to a temp file and is swapped in, so a reader
  never sees a partial file.
- **Starting the runner.** When no runner holds the queue lock, the clients request a start: they run
  `/bin/launchctl kickstart gui/<uid>/<label>`. The slot client (`LocalSlot`) reads the uid only when it builds that
  launchd domain, so a client builds where `os` has no `getuid` (Windows). They find the label from the installed plists in `~/Library/LaunchAgents`
  through `share/codeteam_buildq_labels.py`: a plist that runs this checkout's `bin/codeteam-buildq` on the queue, its
  queue being `CODETEAM_QUEUE_DIR` or else the checkout's `run/queue`; when several match, the first in name order (the
  runner lock lets only one serve the queue). Sessions run the team checkout's wrappers (its `bin/` is first on PATH),
  so that checkout's clients find its installed job; a worktree's own copy matches no plist and, without the override, starts
  nothing. launchd starts the runner outside the client's process tree and throttled
  scheduling context (Q-31, swift-host-slowdown). `zone-tool` waits for the lock and a fresh heartbeat;
  `codeteam-slot` waits for the lock. The tree walk never signals the runner or its intermediate ancestors and does
  not descend through the runner. The job's own pid is signaled even if it is an ancestor, since a signal to a parent
  does not reach its children (decision 155 in v2/DECISIONS.md).
  Without `CODETEAM_BUILDQ_LAUNCH`, a client that finds no label starts nothing, and its reason names the queue and the
  LaunchAgents folder, says no installed launchd job serves it and names the override. Submitters fall back with
  `build queue unavailable` on stderr; `job wait` does not run the test. The override selects a launchctl substitute
  for any queue, given the label only when one was found; see `INTERFACE.md` for the test seam and errors.

Files: Q is `run/queue/` (0700, its files 0600); `run/queue.toml` (config, read at every decision), `run/queue-runner.json` (the runner's
heartbeat and state, with each team's running and waiting count under `teams`), `run/queue-history.jsonl`, `run/buildq-holds.log` (the hold log), `run/buildq.log` (launchd's output for
the runner).
The runner writes its heartbeat at the end of each decision, and also rewrites it every `CODETEAM_BUILDQ_TICK` while
one of the decision's writes waits for `Q/.lock`, so a decision slowed by that wait is not read as a dead runner (one
slow for another reason beats only at its end). The wait lasts at most `CODETEAM_BUILDQ_LOCK_WAIT` seconds (30 by default; 0 or less gives up at once). A write that
gives up, or cannot take the lock, writes nothing and ends the decision as a raise, so the runner writes no job file
without `Q/.lock`. A decision that raises, including one whose lock wait gave up, writes no end-of-decision heartbeat,
and the next decision writes no wait beat, so a runner whose decisions keep raising, or whose `Q/.lock` is never let go,
goes stale, and clients build for themselves. A raise in one job's work, other than a lock stall, ends nothing: that
job sits out its own steps and the others go on. The slot client's write of its tool's exit waits for `Q/.lock` with no
bound; the exit-4 retry's own writes are bounded (above).

**Known limit.** The runner never kills a slot job: it cannot see the job's output. A hung direct `swift test` or
`cargo test` holds its slot until someone stops it. A gated `xcodebuild` (an info-flag call execs
the tool) runs as a child of the silence watch in `bin/buildq/slot/`, which copies its stdout and stderr through and
passes TERM, HUP, USR1 and USR2 on at once, and INT and QUIT after 2 s if the child still runs. When the child
prints nothing and its tree is under `CODETEAM_HANG_CPU_PCT` for `CODETEAM_XCODEBUILD_SILENCE` seconds (default 1200,
above moot's own 900 s idle watch so that fires first), the watch prints one `FAILED: <scheme>: xcodebuild printed
nothing for <M.m> min (...); last output: <line>` line on stderr, ends the tree (TERM, then KILL of what survives after
10 s) and exits 124 (the job records exit 124). A gated tool that holds a slot job runs as `run_tool.py`'s child, which passes TERM,
HUP, USR1 and USR2 on at once and INT and QUIT after 2 s. Both supervisors register each of these signals only where
the platform has it: on Windows only TERM and INT, and INT alone is delayed. Both start the tool in its own process
group (ADR 2072), so a terminal's INT or QUIT reaches only the supervisor, which passes it on 2 s later; on Windows the
interrupt reaches the tool as `CTRL_BREAK_EVENT`. Both also give the tool its input from `/dev/null`, so a tool that
reads the terminal from its own group gets end-of-input instead of stopping on SIGTTIN. A hung build's survivors are
ended with the platform's kill signal (SIGKILL where the platform has it, SIGTERM otherwise). A gated call inside a
runner job, or one with no job file,
execs the tool at once. A SIGKILL sent to the slot's own pid alone cannot be passed
on: the tool runs on, and the runner settles the job `done` with exit `"unknown"` (SPEC-build-job-exit §2.5).
Zone-tool runs, which Stage 1 and land's jobs use, are under the full rule in zone-tool and the runner's backstop on
run jobs.

**How a job ended.** A settled job file has `exit`: the process's exit code, minus N when signal N killed it, or
`"unknown"` when nothing could collect it (the job never started; the runner adopted a run job after a restart; a slot
job's `codeteam-slot` was gone without recording). `exit_reason` says `killed by SIG<NAME>` for a signal on a runner or codeteam-slot job (a zone-tool fallback job killed by a signal records the negative exit only, no reason), why for
`"unknown"`, and is null for a plain exit code. `reason` keeps its own meaning (why broken, fallback, hung). A broken
run job keeps its exit code (SPEC-build-job-exit §1). A ccjin run job is settled by its process's exit alone: no record is read and no history line is written. Exit 0 is `done` with result `PASS`, exit 1 is `done` with result `FAIL`. Any other exit, a kill by signal, or a job the runner adopted after a restart is `broken`, with the reason "ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check code among them, a kill by signal, or a job the runner adopted after a restart)", and keeps its `exit` and `exit_reason` as above. A ccjin job stopped by the hang backstop is `broken` with its `hung:` reason, as for any run job. A ccjin job whose write stalled or whose work kept raising also settles by its exit once its process is over.

**Priority throttle.** `bin/codeteam-throttle` (cron, every minute) lowers build and test processes to nice 15 when
the 1-minute load is at or above the logical core count, both read from `sysctl`. It exits 0 and renices nothing when
`sysctl` is absent or fails, or gives a non-number core count or load. `CODETEAM_THROTTLE_PATH` replaces the script's
PATH; the default is `/opt/homebrew/bin:/usr/local/bin:/usr/sbin:/usr/bin:/bin:/sbin`.

## Install (Bob, not run here)

`codeteam-buildq install` writes the runner's launchd job from this Mac's home and the checkout it runs from, and loads it. Before writing anything it boots out the `com.bob.codeteam-buildq` job, whatever it runs, then every other `com.bob.` job whose plist in `~/Library/LaunchAgents` runs this checkout's `bin/codeteam-buildq`, whatever its label suffix (such as `com.bob.codeteam-jj-buildq`), found by program path through shared's `old_prefix_labels`, each through shared's `retire_old_label`, which removes every plist in `~/Library/LaunchAgents` whose Label is that label, under whatever file name it has, and `<label>.plist`, whether or not its bootout worked; a `com.bob.` job with another suffix that runs another checkout's program is left alone. While launchd still has any of those jobs loaded it writes no plist, names the label and exits 1. Otherwise it creates `~/Library/LaunchAgents` and `<checkout>/run` if missing, writes `~/Library/LaunchAgents/<LABEL_PREFIX>.codeteam-buildq.plist` (`LABEL_PREFIX` of `share/codeteam_runner_jobs.py`, now `com.codeteam`) and loads it through shared's reinstall; when the reinstall gives a reason (the bootstrap fails, or the old job is found loaded again) it removes the new plist, prints the reason and exits 1. Nothing is kept in `share/`: the plist is generated at install, never copied.
The runner job is built with `dan.model.launchd_job.launchd_job`. It runs the interpreter that ran `install` (3.11+) on `<checkout>/bin/codeteam-buildq` with `--standby`, with KeepAlive, RunAtLoad, ProcessType Interactive and no `WorkingDirectory` and no `CODETEAM_QUEUE_DIR`, so it serves that checkout's `run/queue`; standby waits for the runner lock. `PATH` (`~/.cargo/bin:/opt/homebrew/bin:~/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin`) and `HOME` are written from the machine home as absolute paths, and stdout and stderr go to `<checkout>/run/buildq.log`. Run it from the checkout the team runs from; installing again replaces the job, which stops the runner while the job reloads.
The clients find the job by its ProgramArguments, not its label, so they serve under any label whose plist runs this checkout's `bin/codeteam-buildq` on the queue. With `CODETEAM_BUILDQ_LAUNCH` unset and no plist that serves the queue, the
clients find no label and refuse without calling launchctl, their reason saying no installed launchd job serves the
queue; with the plist there but not bootstrapped, launchctl answers 113 ("Could not find service") and the reason
says the job is not loaded, naming `<agents>/<label>.plist`. Either way the build or test falls back to running locally.
A waiter finding the runner dead attempts to start it again.

The watchdog reads land, recheck and validate jobs under either prefix: the `com.codeteam` job decides whenever launchd answers for it, and the `com.bob` job is read only when it does not (or, for `runs_from`, when the `com.codeteam` plist does not read). `codeteam-watchdog install`, before writing anything, boots out the `com.bob.codeteam-watchdog` job, whatever it runs, then every other `com.bob.` job whose plist in `~/Library/LaunchAgents` runs this checkout's `bin/codeteam-watchdog`, whatever its label suffix, found by program path through shared's `old_prefix_labels`, each through shared's `retire_old_label`, which removes every plist in `~/Library/LaunchAgents` whose Label is that label, under whatever file name it has, and `<label>.plist`, whether or not its bootout worked; a `com.bob.` job with another suffix that runs another checkout's program is left alone. While launchd still has any of those jobs loaded, it writes no plist, names the label and exits 1. Otherwise it creates `<checkout>/run` if missing, writes its plist and loads it through shared's reinstall; when the reinstall gives a reason (the bootstrap fails, or the old job is found loaded again) it removes the new plist and exits non-zero (a missing job or file is not an error). The watchdog job uses `dan.model.launchd_job.launchd_job`; its PATH is `/opt/homebrew/bin:<home>/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin`, with the machine home expanded to an absolute path.
