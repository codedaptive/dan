# The build queue (settled S-16, REQUEST #1189)

Spec: `design/Designer-Codeteam/specs/SPEC-build-queue-2026-11-03.md`. The interface (job file, verbs, exit codes,
environment knobs) is in `INTERFACE.md`; this file holds the lane's working notes: what the queue is and how to install it.

The decisions made without Bob are decisions 134-160 in v2/DECISIONS.md, and the acceptance results, the R-6 proof and the read-once timings are in v2/RESULTS.md (build queue).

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
  one exception is a job `zone-test` answered from an existing record (decision 159 in v2/DECISIONS.md): `done`, `answered: true`.
- **The environment.** A run job carries the submitter's whole environment (`env`) for the life of its file, in every
  state (queued, running, done or broken). The runner starts the child with it.
- **One read per decision.** A decision lists and reads Q once and updates that snapshot as it writes (decision 160 in v2/DECISIONS.md).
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
  submit, or a shell timeout, never reaches it. The runner also never signals itself or its ancestors (decision 155 in v2/DECISIONS.md).

Files: Q is `run/queue/` (0700, its files 0600); `run/queue.toml` (config, read at every decision), `run/queue-runner.json` (the runner's
heartbeat and state), `run/queue-history.jsonl`, `run/slot-timeout`, `run/buildq.log`.

## Install (Bob, not run here)

The plist `share/codeteam-buildq.plist` keeps a runner in standby for launchd (`--standby`: it waits for the runner lock,
so it never fights a runner that `zone-tool` or `codeteam-slot` started, and takes over when that one dies). Its paths are
absolute under `/Users/bob/devlop/codeteam`. After the promote:

    cp /Users/bob/devlop/codeteam/share/codeteam-buildq.plist ~/Library/LaunchAgents/com.codeteam.buildq.plist
    launchctl bootstrap gui/$(id -u) ~/Library/LaunchAgents/com.codeteam.buildq.plist

Remove with `launchctl bootout gui/$(id -u)/com.codeteam.buildq`. Without it the queue still works: the first submit starts
a runner (double fork, so its parent is launchd; cwd `/`; log `run/buildq.log`), and a waiter finding it dead starts another.

Copy nothing else: `run/slot-timeout` stays where it is, because Q's parent is `run`. `reap_slots` in `bin/codeteam` goes inert
with the slot files; the runner enforces the same file (decision 147 in v2/DECISIONS.md).
