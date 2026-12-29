# The build queue (settled S-16, REQUEST #1189)

Spec: `team-codeteam/design/Designer-Codeteam/specs/SPEC-build-queue-2026-11-03.md` (outside this repo). The interface (job file, verbs, exit codes,
environment knobs) is in `INTERFACE.md`; this file holds the lane's working notes: what the queue is and how to install it.

The decisions made without Bob are decisions 134-160 in v2/DECISIONS.md, and the acceptance results, the R-6 proof and the read-once timings are in v2/RESULTS.md (build queue).

## What it is

One runner, `bin/codeteam-buildq`, decides which build or test starts. Every `make zone-test`, `make zone-test-one`
(through `zone-tool job submit`) and every gated `swift`, `cargo`, `ccjin`, `cctao` or `xcodebuild` call (through `bin/codeteam-slot`) is a
job file in `run/queue/`. A submitter gets a ticket at once and waits in bounded steps, so it can stop waiting while the
job remains queued or running. The runner starts a run job as a detached `zone-tool test` (own session, its class's nice: `land` 0, `full` 2, `pre` and `post` 5, `dev` 10, never below
the runner's own; the
submitter's environment, its output to `Q/<ticket>.log`), and marks a slot job `running` so the waiting `codeteam-slot`
execs `bin/buildq/slot/run_tool.py`, which runs its tool as a child (a gated `xcodebuild` under the silence
watch), records the tool's exit in the job file and ends the way the tool did.

On a `jin = 0` team (the manifest's `land.jin`, read through the one resolver), a `ccjin prove`, `run` or
`tests-for` whose tree is one of the team's trees is refused before admission, an inherited or held ticket
included. It exits 2 with its one `ccdan slot: ` line, creates no ticket, writes no job and never falls back. Jin's
diagnostic commands, and a call in a repository outside the team's trees (Jin's own isolated tests), are not refused
(SPEC v5.5 §1; creator #47000 and #47016; ADR 0211). The refusal needs a readable manifest that sets `land.jin = 0`
explicitly. With no readable manifest the call is admitted as before (Coord-buildq #47063). Otherwise a call inside a held slot (`CODETEAM_SLOT_HELD`) runs at once for every tool, `ccjin` included. Every slot job
records its tool's resolved path as `binary`. A second submit of the same command in the same worktree and the same
working directory while the first is queued joins it, waits and ends with its exit. The working directory is part of
the key for every tool, since the same argv in another folder can be another command (wtuv#116; ADR 0240). On every
pass the runner settles queued slot jobs whose submitters have gone, by the gone rule below (wtuv#112; ADR 0240). A queued run job is not settled because its submitter is gone; it remains queued for the runner.

**A joined call gets the first call's output.** The job keeps its tool's stdout in `Q/<ticket>.out` and its stderr in
`Q/<ticket>.err`. A call that joined it writes both to its own stdout and stderr, byte for byte, and ends with the
job's exit, for every tool. For a non-shared queued job, the joining notice `ccdan slot: the same <name> is queued
in this tree` is written to the job log, and never to the caller's stdout or stderr, which stay the job's byte for
byte (Coord-buildq #56024; ADR 0277).

**Tao checks take a slot** (creator BUG #45676, Orc-Dan #45708; ADR 0201). On Zeta, 22 Tao checks running at once left
no idle CPU.
- `cctao check` is gated like a build. A cargo call nested inside it runs on that one ticket.
- `cctao --version`, `-V` and `--help`, before any `--`, run at once.
- The client takes the first executable `cctao` on `PATH`, then `~/.local/bin/cctao`. It skips the checkout's `bin/`
  and every `codeteam-slot` wrapper.
- **An identical Tao check joins one already running.** A `cctao` call is identical when it has the same worktree,
  working directory, argv and tree fingerprint as a queued or running one. It joins that job and gets its output, as
  above. The same check of the same tree gives the same answer, so a second run proves nothing new (charter, always
  true 7). Other tools join only while the first is queued, as before.

**Validation takes a slot** (Bob, 2026-12-23, via creator, Q-dan-validation-slots; SPEC v5.5 §10 step 1; ADR 0204).
- Every automatic validation run and every land-check, local or remote, takes its allocation from the queue on the
  host it runs on. That host's one budget serves Dan 1.x and 2.x together.
- Concurrency and reservations stay, and there is no machine-wide lock: suites run side by side up to the budget.
- The run takes one allocation, which every tool nested in it inherits, so no nested call asks for a second one.
- The run's record keeps its queue wait apart from its run time.
- There is no unqueued fallback: a run that cannot get its allocation waits or reports, and never starts outside the
  queue.

**`codeteam-slot --always`: one command under one allocation** (agreed with Dan 2.x, creator #46655; ADR 0206). Dan 1.x
and 2.x keep this contract the same on the host queue they share.
- **The call.** The form is `codeteam-slot --always [--deadline SECONDS] [--record FILE] -- ARGV...`.
  - ARGV[0] is an absolute path, or a bare name found on `PATH` and then in `~/.local/bin`, skipping `codeteam-slot`
    wrappers.
  - These are refused: a relative name with a slash, and `ccjin`, `xcodebuild`, `swift`, `cargo` and `cctao`, which
    have their own gated forms.
  - The class is `slot_class`'s.
  - An `--always` job's file carries the boolean field `always: true`, which both versions' runners read (creator
    #46903). A job with `always: true` never joins or shares another job, and the duplicate sweep never stops one,
    whichever version wrote it. Buildq's rows prove both directions: a job file written by each version is read
    the same way by the other's runner.
- **Exits.**
  - ARGV's own: ARGV ran, and its stdout, stderr and exit pass through unchanged.
  - 7: a named queue fault. Admission failed, the queue folder cannot be written, the runner will not start or goes
    quiet, or the queue is unavailable.
  - 2: a refused or bad call.
  - 4: the deadline passed before the allocation came, and the queued job is withdrawn.
    - **A late grant** (buildq #47293, creator #47310; ADR 0206 amendment 2). The runner may grant the job just as
      the deadline passes. The call then still exits 4 and never runs ARGV. It settles the granted job itself, so
      the allocation is free at once. Only when that write fails is the job left for the runner, which reclaims it
      as `SLOT_GONE` once the caller is gone. A late grant is never used, and never held by a call that has exited.
      - The settle is a bounded write (Coord-buildq #47765; ADR 0206 amendment 3). It waits at most
        `CODETEAM_BUILDQ_LOCK_WAIT` seconds for the queue lock (1800 (30 minutes) by default), as every bounded write does, not
        the call's deadline, which counts queue wait only. So exit 4 can come up to that long after the deadline.
        A settle that cannot take the lock in that time leaves the job for the runner, as above.

  ARGV never ran to completion on 7, 2 or 4. On 2 and 4 it never started.
  - **ARGV runs at most once per call** (buildq #47293, creator #47310; ADR 0206 amendment 2). The runner reaps a
    slot that printed nothing for its silence limit with no live child, and kills what is left. It also stops a
    slot that runs past its wall time: it settles the job broken and kills its children (Coord-buildq #47765;
    ADR 0206 amendment 3). A reap or a wall-time stop while an `--always` ARGV runs can therefore stop ARGV
    partway. Both are handled alike, and ARGV's exit from the kill is never passed through as its own.
    - The call then exits 7 and never runs ARGV again. After a reap it settles the requeued job, so the job
      neither runs again nor holds an allocation. After a wall-time stop the runner has already settled it broken.
      A gated tool's wall-time stop is unchanged.
    - Its one `ccdan slot: ` line says that ARGV started and the runner stopped it, naming the reap or the wall
      time, so its effects may stand and a retry is not known to be safe. With `--record`, the record's `started`
      is set.
    - On every other 7, the line says ARGV did not start, and `started` is `null`.
    - So a caller can tell "nothing ran" from "something ran and was stopped", and no queue error reads as a safe
      retry of a command that ran. The gated tools' requeue and rerun (exit 75 on a fault) is unchanged. Each of those exits writes exactly one stderr line starting `ccdan slot: ` with the
  reason, and that line is how a caller tells them from ARGV's own exit. There is never an unqueued run.
- **Inheriting.** The authority is a verified live ticket, never a flag, and no request flag is read. On the host
  where the call runs, the ticket's job file must exist with state `running`. Its pid must be this process or an
  ancestor, and that pid's process start time must match the one the job recorded. Then ARGV runs at once on that
  ticket. A stale, dead, reused-pid, unrelated or missing ticket is not inherited, and the call takes a new ticket.
  The start time is the job's stamp of when its pid had started: `submitted` for a slot job, `started` plus 1 s for
  a run job the runner started, and `pid_stamp` for a `zone-tool job submit` fallback job. A fallback's pid moves
  from the submitter to its detached child, so the fallback writes `pid_stamp` in the same write as each pid, taken
  after that process started: at the claim for the submitter, and after the spawn for the child (shared #48456;
  ADR 0206 amendment 5). A ticket whose job has no stamp is never verified on its pid alone (Orc-Dan #48415; ADR
  0206 amendment 4). When a running job has a null pid and a runner is alive, the slot client waits for the pid for at
  most `CODETEAM_BUILDQ_START_WAIT` seconds (default 10), measured from the start of that wait. If the bound expires,
  the ticket fails verification and the call takes a new ticket; the client leaves the running job for the runner to
  settle.
  - **One predicate for alive** (shared #48691; ADR 0206 amendment 6). Every check where a job being alive lets a
    caller take or keep a ticket, count a twin or the same build as running, or skip a run asks
    `dan.model.job_alive(job, pid_alive)`. It is true only for an int pid with a start time from `pid_started`, and
    that pid alive from that start. A job with no stamp is never alive to it. The gone rule below is the one other
    judgment of a job's process, and it is not this predicate.
  - **Every gated tool, the same** (buildq #47293, creator #47310; ADR 0206 amendment 2). The slot client holds a
    turn for every tool it gates only on the same verified ticket. A variable alone grants nothing: neither
    `CCDAN_SLOT_HELD` nor a `CCDAN_BUILDQ_TICKET` that fails the check (`CODETEAM_` names before the cutover). Without
    a ticket that passes, the call takes a new ticket. So no inherited variable lets a call bypass the queue. If a named
    running run job still has a null pid while the runner is alive, the client waits and rereads until the pid is written,
    the job stops running or the runner is gone; a slot job with a null pid is not held.
- **Deadline.** `--deadline` counts queue wait only and never limits the run.
- **The record.** With `--record FILE`, the call writes one JSON object to FILE when it ends, on every exit:
  `{ticket, inherited, submitted, started, finished, waited_s, ran_s, exit}`, epoch seconds for the times. A field
  that does not apply is `null`: no ticket on a fault before admission, no `started` on a deadline. An inherited
  call has `inherited: true` and `waited_s: 0`. This is how a caller learns its own queue wait apart from its run
  time. The job file stays the queue's own data, and no caller reads it.
- **Remote.** The call goes inside the ssh command, so it takes the destination host's queue and ticket. A
  `--record` FILE is a path on that host.
- **Names** (SPEC v5.5 §30). They are `CCDAN_QUEUE_DIR`, `CCDAN_SLOT_TICKET` (set for the child),
  `CCDAN_BUILDQ_TICKET` (set by the runner) and `CCDAN_SLOT_HELD`, read through `env_name`, with no alias. Until
  1.x's names cutover, each live manifest names both queue keys, pointing to one folder (creator's setup), and no
  ticket passes between the versions.

For a gated cargo call the slot client takes the first executable `cargo` on `PATH`, then looks in `$CARGO_HOME/bin`
when `CARGO_HOME` is set, then in `~/.cargo/bin`. It skips the checkout's `bin/` and every `codeteam-slot` wrapper.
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
  5 runs, 1 to the budget; with no history, 4 for a `full` or `land` job and 1 for the others; `slot_cost` (1) for a slot job). The runner prices a queued job, and `build_jobs` prices a job without a cost by the same rule. Jobs started by the
  quick lane are not counted against it when the runner decides a start; the heartbeat's `used` still includes them.
  - **A slot job's own workers are capped** (creator #48162, Coord-buildq #48171; ADR 0226). Every gated tool that
    runs parallel workers of its own runs with at most `CODETEAM_JOBS_PER_SLOT` (4) of them, set through its own
    jobs option or environment when the caller set none, as `with_jobs` already does for cargo, swift and
    xcodebuild. `cctao check` is one of them. Such a job costs `slot_cost`. A gated tool whose workers cannot be
    capped costs its worker count, so the budget never counts one unit for a job that fills the host.
    - **`cctao`'s engines** (Coord-buildq #48280; ADR 0226 amendment 1). `cctao` has no worker option of its own
      and passes its environment to each engine. So a slot `cctao check` sets `CARGO_BUILD_JOBS` (clippy),
      `RAYON_NUM_THREADS` (ruff) and `GOMAXPROCS` (the Go engines) to the slot's jobs, unless the caller set them.
    - **A gap held open.** ast-grep and swiftlint take no cap from the environment, and Tao passes ast-grep no
      `--threads`. So those engines still run uncapped. Until Tao takes a jobs setting from its environment and
      passes it to both, a slot `cctao check` costs `slot_cost`, not its worker count. Costing it at its worker
      count would run every team's checks one at a time, and an oversubscribed host only runs slower. This is
      the one exception to the worker-count rule above, and it ends when Tao ships the caps.
    - **The key asked of Tao** (creator #48290, Coord-buildq #48296; ADR 0226 amendment 2). `CCTAO_JOBS`, named
      like Tao's other variables. A positive integer N bounds every engine `cctao` starts that can be bounded to
      at most N workers: ast-grep through `--threads N`, and the engines that read `CARGO_BUILD_JOBS`,
      `RAYON_NUM_THREADS` or `GOMAXPROCS` get N where those are unset. Unset keeps Tao's default. Any other value
      also keeps Tao's default, with one warning line naming the key, so a bad setting never stops a check. Tao's
      report names the bound each engine ran under, or that it had none. Once Tao ships it, a slot `cctao check`
      sets `CCTAO_JOBS` to `CODETEAM_JOBS_PER_SLOT` unless the caller set it, beside the three keys.
    - **What stays unbounded** (creator #48314; ADR 0226 amendment 3). SwiftLint has no worker control, and one
      process does not bound its workers, since it runs threads of its own. An engine value the caller set above
      the slot's jobs is not bounded by the slot either. In both cases the job's real worker count is not known.
      So the exception above stands until Tao's report shows every engine of a check bounded at or below the
      slot's jobs, and creator's temporary admission limit for `cctao` stays in force while it does.
- **Team guarantee** (decision 555 in v2/DECISIONS.md): ahead of the classes, a team with a startable job waiting and
  no job running (any class, run or slot) starts one job: the first class in start order with a startable non-Jin job of
  that team, the oldest submitted there; when several teams qualify, the team whose job was submitted first goes first, and
  each starts in the same decision. It may take the budget over its figure, and the ceilings, the reservation and
  `DEV_CCJIN_SHARE` do not apply to it, nor to the quick lane, which obeys the same holds (xzpk#2; ADR 0240); it obeys the same holds as a class's next job (priced, not warm-held, not held by swap, and no running
  job in its worktree with the same port, per `lib/dan/buildq/job_port.py`: the port is rust or swift for a zone test
  in a Cargo or Swift package (rust for a folder with `/rust`, swift for a missing worktree or folder), the folder for
  any other zone test (a Swift zone test's port narrows to `swift <package root>` only as the next paragraph says); a repo job gets the port a zone test on its folder gets; every lane job shares one port,
  `lane tests`, so lane jobs take turns with each other but not with a zone test or repo job; a slot job's port is
  its key; and any other job's is `*` (the whole tree, matching every port)).
  **Swift packages with their own build root** (creator #60837, buildq #60779; ADR 0284). A Swift zone or repo
  test's port is `swift <package root>`, where the package root is the nearest folder at or above the test's folder,
  inside the worktree, holding a `Package.swift`, written relative to the worktree, only when the team declares that
  each Swift package builds into a root of its own: `[env] CODETEAM_SWIFT_BUILD_ROOT = "package"` in its manifest
  (creator's setup value; Moot's per-package DerivedData is the case), read from the job record, which keeps it
  (`job_env_keep`). Two such jobs in different package roots run side by side; two in the same root take turns. In
  an unkeyed Swift package, a missing worktree or folder, an outside-tree folder in the keyed case, or an error resolving
  the keyed root keeps the `swift` port for the whole tree. A folder in no package keeps its normalized folder port.
  A `swift` port matches every `swift <package root>`
  port in the same worktree, so a job whose root is shared or unknown waits for, and holds off, every Swift job
  there. Rust keeps one port per tree, because its packages share one cargo target folder. The budget, the
  ceilings and every other hold are unchanged. Nothing is kept for a
  team with nothing waiting. A job's team is its `team` field, or else the first `team-` folder of its worktree; a job
  with neither is in the shared pool only. Such a start writes
  `guarantee: "team"` into the job file with its `running` mark.
- **Origin** (creator #47818, Orc-Dan #47852; ADR 0223). Every job file names where its work came from in three
  plain fields, written at admission and never changed after:
  - `source`: what submitted the job. `manual` for a call an agent or session made itself, or else the stable name
    of the automatic producer, such as `review-sweep` or `ting-queue-run`, one name per producer.
  - `zone`: the zone whose work the job serves, or `null` for work that serves no one zone.
  - `session`: the codeteam session the job was submitted for, such as `Coord-land`, or `null` when no session
    started it, as for a timer.

  The submitter supplies them, and a value it does not know is `null`, never a guess (Coord-buildq #47948;
  ADR 0223 amendment 1):
  - A producer names itself in `CCDAN_JOB_SOURCE` and the zone its job serves in `CCDAN_JOB_ZONE`. The session
    is `CCDAN_SESSION`. All three are read through `env_name`, like the other §30 names. `CCDAN_ZONE` is the lane
    folder's path, not a zone name, so it never fills `zone`.
  - `source` is `CCDAN_JOB_SOURCE` when set. Otherwise it is `manual` when `CCDAN_SESSION` is set, and `null` when
    neither is, as for a timer or a producer that does not name itself. They are attribution only:
  no field grants admission, priority, a slot or an exemption, and an automatic job takes the same team admission
  as a manual one. A job file without them, as every older one is and as Dan 2.x writes until it adopts them, reads
  as all three `null`.
- **Long lane:** a `ccjin prove --full` (a `ccjin` slot job whose command holds `prove` and `--full`) starts only in
  the long lane. At most `LONG_MAX` (1) runs at once, oldest first, under guarantee `long`. The long lane is checked
  before the team guarantee and, like the quick lane, runs outside the shared budget. A second `--full` prove waits
  for the first and never takes a ccjin slot.
- **Quick lane** (production D618, commit 87e7bb3; Bob 2026-11-22): after the team guarantee, while fewer than 4 (`QUICK_MAX`) jobs started
  by it are running, the oldest submitted queued non-Jin job that takes seconds starts, outside the budget, the ceilings and the
  reservation. A job is quick only on evidence: it has at least 3 recorded runs whose median wall time is under 60 s
  (`QUICK_WALL_S`). Being Cargo work makes no job quick. A cargo slot build with no such history, a `cargo check`,
  `cargo c` or `cargo clippy` among them, is scheduled normally under its ticket, with the jobs-per-slot setting it
  inherits (Bob, 2026-12-23, via creator #44349; ADR 0194). It obeys the same holds as the team guarantee.
  - **One ticket per compile tree.** Every compile that Tao's and Make's paths start takes one ticket, its child
    inherits the ticket's job limit, and no nested wait asks for a second ticket for the same tree.
  - **Unchanged by this:** the budgets, the load policy, the team guarantee, the shared pool, the quick lane's size,
    the class shares and the Jin rules.
  Such a start writes `guarantee: "quick"` into the job file with its `running` mark, and the shared pool does not
  count it among the running jobs.
- **Jin lanes** take gated `ccjin prove` jobs (not `--full`) after their plan has been estimated. Each team has one
  reserved Jin slot (a job with no team shares one slot with the other teamless jobs), beside a shared pool of
  `jin_pool_slots` (default 4). A prove estimated under `pool_cutoff_min` (default 5) takes the pool, or its team slot
  when the pool is full. A prove takes only its team slot, and waits when that slot is busy, in three cases: its estimate
  is at or over the cutoff; it has no stored time (no estimate, a partial or unknown one, or a plan that failed or took
  over 30 s); or the last settled run of the same team, worktree and command took longer than the cutoff.
  `ccjin_slots` stays the cap on all running ccjin jobs. The lanes take queued proves with `front` set first (a
  Jin 1 `ccjin` prove that exited 4 comes back with `front`; a Jin 2 one never does), oldest first among them, then the rest, oldest first. For these
  jobs the lanes replace the team guarantee, the quick lane, the class pool and the dev ccjin share. A lane start is
  decided by the lane rules and the job's own holds (swap, warm, tree), not by the CPU budget or class shares; while it
  runs, a lane job's cost still counts in `used` and in its class's running count, so other jobs are admitted against
  that load. Jin lane jobs take no place in their class's start order: they are never a class head, never count in
  round-robin, and no class job waits behind one. Each queued lane job still gets a `position` in its class: the class's
  own jobs are numbered first in start order, then its queued lane jobs continue the numbering in lane order (front jobs
  first, then oldest). A lane job's `estimated_start` is when its team slot is expected to free (the running team-lane
  job's start plus its `jin_estimate_min`); for a short prove whose team slot is busy, the earlier of that time and the
  earliest running pool job's expected finish, while every pool slot is taken (the pool's time alone when the team's time
  is unknown). It is empty when a free slot, its team's or the pool's, would take the job now, or when no time is known;
  a job queued behind one that starts now on the same team slot counts that slot as busy with no known finish. Full proves
  keep the long lane; other Jin jobs keep `DEV_CCJIN_SHARE`; non-Jin jobs are unchanged. A started job's file carries
  `lane` (`team` or `pool`) and `lane_reason` (estimate N min under cutoff, estimate N min over cutoff, no stored time,
  overran last time); a waiting job carries `lane_reason` `team slot busy` or `pool and team slot busy`. A job requeued
  for any reason (a reaped silent slot, an exit-4 retry, a reconcile) loses `lane` and `lane_reason` until it is routed
  again. The runner log writes `start <ticket> lane <lane>: <reason>`.
- **Classes**, in start order after the team guarantee, the quick lane and Jin lanes (the shared pool): `land` (guaranteed
  2, no ceiling), `full` (1, 1), `post` (1, 2), `pre` (1, 2), `dev` (1, no ceiling). A job may start when its class is
  under its guaranteed share, or when the budget has room for its cost plus what the other classes' waiting jobs reserve,
  and its class is under its ceiling. Inside a class the next job is the oldest of the team whose last start in that
  class is least recent (round-robin by team). Dev keeps `DEV_CCJIN_SHARE` (2) of the `ccjin` slots, never more than
  `ccjin_slots - 1`. Land, full, post and pre share the rest. Either side can use the other's spare slots while the
  other has no queued `ccjin` job that its holds would let start. A queued job counts as waiting for its side only
  when its own holds pass and its team guarantee or the class pool would start it without the share limit; a job held
  by the pool's budget, ceiling or another class head does not reserve its side. Below 2 slots nothing is kept back.
  Full proves run in the long lane and count against neither side.
- **Guards.** Load never holds a start. Over `swap_max` (0.9) no `dev` job starts. A job whose worktree is still being
  warmed (its `codeteam-warm.lock` is flock-held) is skipped until the warm ends.
- **Restart.** The runner settles every job from the job files and its own children (`Popen.poll`), adopted ones by pid
  (and the job's start stamp) and the record's mtime. A run job (its own child or an adopted one) whose process is gone without a fresh record, newer
  than `record_mtime`, is `broken` ("process gone without a fresh record"), whatever its exit code; none runs twice. A ccjin run job (the team manifest's `[land] jin` decides: it is 2 in the manifest the job's env's `CODETEAM_MANIFEST` names, and a running job that recorded `jin2` at its start is judged from that record) writes no test record, so the fresh-record rule does not apply to it: it settles by its process's exit (see "How a job ended"). The
  other exception to the fresh-record rule is a job `zone-test` answered from an existing record (decision 159 in v2/DECISIONS.md): `done`, `answered: true`.
  A ccjin job the runner adopted after a restart, whose exit it could not collect, still settles `broken` with exit `unknown`. When the job's log, after its `log_offset`, holds Jin's JSON report with an exit, the reason is `Jin's report gave exit N[; refusal: R][; M tests remaining].`; otherwise it is `ccjin prove gave no exit of its own (exit unknown).` The job is not requeued, and an in-flight prove restarts on Jin (`jin2`) as before.
  A runner that ends while jobs run leaves its reason line in `buildq-runner.log`. The next runner adopts those jobs and settles them as above.
  A run job stopped by the runner's hang backstop settles `broken` with its `hung:` reason when its process is gone.
- **Claim marker.** Whoever starts a run job (the runner, or zone-tool's fallback) first creates `Q/<ticket>.claim`
  exclusively, a JobClaim (pid, host, time) on one JSON line; a job whose marker exists belongs to its claimer and is
  skipped for the rest of the decision. Whoever settles the job removes the marker. A queued run job whose marker names
  a dead pid on this host settles `broken` ("claimed by pid <pid> on <host>, which ended without running or settling
  the job"); a marker that cannot be read, names another host or names a live pid is left alone. If creating the
  marker raises a file error, the runner appends one deduplicated `runner-claim:` fault line; the job stays queued
  and unclaimed, the decision skips it, and it is not counted as a raise. On any raise or signal after the claim,
  the runner removes the marker only while it still holds its own claim (pid, host, time). A queued run job settled
  `broken` by the stall or repeated-raise settle below while a live claimer holds its marker cannot then run: the
  claimer's running write, which expects `queued`, is refused.
- **Settling from the runner's memory.** A queued job whose write gave up waiting for `Q/.lock` is settled `broken` by
  the first decision that gets the lock, with a reason naming `Q/.lock`. A running run job whose process is over by
  then settles by the ordinary rules (a ccjin job by its exit, any other by its fresh record), with the `Q/.lock`
  reason where no fresh record settles it. A running slot job whose process is gone settles `broken` with that reason.
  A live one keeps running (the runner logs it) and settles by the ordinary rules when it ends.
  A job whose own work raised in `JOB_RAISES` (3) decisions running: a queued one is settled `broken` as never
  started, with the error in its reason; a running one waits until its process is over and then settles as a stalled
  one does, with the error as its reason where no fresh record settles it or settling it raises too; a done or broken
  one is left as it is. A running job that raised still counts for its tree, team and the budget, and sits out its own
  steps. A file error creating a claim marker is not such a raise (see Claim marker).
  Each decision first checks each job's `cost`, `started` and `finished` (numbers) and `team` and `worktree`
  (strings). A job that fails is kept in the decision's view with those fields None, and the raise is tied to it. With
  an unreadable team it starts nothing, and while it runs it counts for the team its worktree names, or for none. A job
  file whose `state` or `class` is not a string is skipped like any malformed file.
  A running job's process counts as gone when the runner's own child has exited. With no child, it counts as gone when
  its pid is None or not alive or, given the job's start (`submitted` for a slot job, `started` plus 1 s for a run job
  the runner started, `pid_stamp` for a fallback job), a different process now holds that pid. A fallback job with
  no `pid_stamp`, written before the field, is judged on its pid alone, as before. This rule settles a job broken,
  so it errs toward alive: for a stamped job it is `not job_alive`, and only an unstamped fallback differs. It stays
  the runner's own, with no other caller (ADR 0206 amendment 6).
- **Hang backstop.** The runner judges a run job using the shared `CODETEAM_HANG_WINDOW` and `CODETEAM_HANG_CPU_PCT`
  settings from the job's submitted `env` only, the environment handed to the child; the runner's own environment
  does not supply missing settings. The runner requires both no growth in the job's log
  and tree CPU below the threshold over twice the configured window, giving zone-tool's own watchdog the first
  chance to write HUNG. Each ticket's watch starts at its first observation; a restart starts a fresh window. For a
  child the runner started, it retains the two hang settings from start until the child is forgotten, even if the job
  settles and its env is cleared before the first observation; it does not retain the env itself.
  A child the runner adopted after a restart keeps the hang settings it had at adoption, since settling clears the
  job's env.
  One process table is shared by the run jobs at each decision, excluding the runner and its subtree from CPU.
  A hung tree gets TERM, then KILL after 10 seconds on a later decision if still alive.
- **The environment.** In `queue.toml`'s `[job_env]`, `drop_affixes` and `drop_parts` are read independently. A key
  whose value is not a list contributes no additional patterns and produces a stderr diagnostic; the other key still
  applies. A list's invalid entries are dropped individually with a diagnostic, while its valid entries still apply.
  A run job carries the submitter's environment (`env`) while it is queued or running; its
  env is `{}` once it settles (done or broken), and the runner empties settled records' env when it starts (D560). The runner
  starts the child with it (a stuck `Q/.lock` stops that clean at the write that gave up, and the runner serves on).
  The `[job_env]` `drop_affixes` and `drop_parts` lists in queue.toml extend the built-in secret-name filters. Entries
  are stripped before matching; each blank or non-string entry is dropped with a stderr line, leaving the other entries
  and built-ins in force. A value that is not a list rejects the configured patterns. An empty `CODETEAM_QUEUE_CONF`
  is treated as unset.
- **One read per decision.** A decision lists and reads Q once and updates that snapshot as it writes (decision 160 in v2/DECISIONS.md). The claim markers that listing shows are the only ones read that decision.
- **Fallback.** A `ccjin` slot call never falls back to running outside the queue, and neither does any test or check
  zone-tool runs (ADR 0231): its fallback below runs under `codeteam-slot --always`. A `ccjin` call refused because
  the queue cannot take it says so with the same words, `build queue unavailable (<why>); not run`, so a reader tells
  a queue fault from a check result and from a fallback (xvvk#59; ADR 0240). With `CODETEAM_SLOT_NO_FALLBACK=1`,
  any gated slot call also refuses a queue fault with exit 7 and one `ccdan slot: ` line instead of running unqueued;
  an already written job is settled broken. Otherwise each client falls back
  on exactly these, with one line on stderr:
  - `codeteam-slot` at admission: any exception on the queue path; no runner (none alive after `CODETEAM_BUILDQ_START_WAIT`); a
    heartbeat older than `CODETEAM_BUILDQ_STALE` (60 s) while its job is still queued. It marks its job `running` with
    `fallback: true` (only while it is still `queued`) and execs `run_tool.py` on the job file it wrote, which runs the tool (`xcodebuild` under the silence watch) and
    records its exit, so the job ends `done`.
    It reads a blank `CODETEAM_BUILDQ_START_WAIT`, `CODETEAM_BUILDQ_TICK`, `CODETEAM_BUILDQ_STALE` or
    `CODETEAM_JOBS_PER_SLOT` as unset (the default); any other value it cannot read as a number is an error.
  - `zone-tool job submit`: the same three, and the stale heartbeat counts during `--wait` too, while the job is still
    queued. It marks its job `running` with `fallback: true` and `record_mtime` (only while still `queued` and no live
    running job holds its worktree and port, `tree_busy`; port `*` holds the whole tree) and runs `zone-tool test`
    in a detached child in its own session, with `CODETEAM_BUILDQ_TICKET` set to the job's ticket, so a nested
    `codeteam-slot` build starts at once and a nested `job submit` runs in place; the job's pid becomes the child's,
    and the child marks the job `done` with its exit. With no ticket (the queue failed) it runs at once, in a child
    of the client. **Either child runs under `codeteam-slot --always`, never outside the queue** (Orc-Dan #48971;
    ADR 0231). So this fallback is a second way into the queue, not a way around it. The spawn drops
    `CODETEAM_BUILDQ_TICKET`, so the slot takes a turn of its own and does not read the fallback's claim as a held
    one; the child then sets the ticket for its own nested calls. On a slot fault (exit 7, 2 or 4 with its
    `ccdan slot: ` line) the test did not run: the job settles broken with zone-tool's `got no build slot` line as its
    reason, and submit exits 7. When `codeteam-slot` is not found, or the child cannot start, the job settles broken
    with exit 2 and submit exits 2, with nothing run and the test never run in the client's own process. While the tree is busy,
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
  lock), `"tree"` (`behind` the running job holding its worktree and port; value its port), `"lane"` (`behind` the
  running lane job holding its team's slot, empty when none; value its `lane_reason`), then the shared pool's
  `"share"` (value `slots` and `running`), `"ceiling"` (value `running` and `ceiling`) or `"budget"` (value `used`, the head's `cost` and `budget`), with
  `behind` the class head it waits behind when that is another job. A change is a new `hold` or `behind`; an unchanged
  hold, or one whose value alone moved, writes nothing more, and a job that leaves the queue and returns logs afresh.
  A queued job whose class is not one of `land`, `full`, `post`, `pre`, `dev` (`CODETEAM_SLOT_CLASS` takes any value) has no
  class head to be judged against and writes no line; nor does a job with no hold before the pool's, whose class has no
  head, or whose class head the pool admits now (as when a warm lock frees between the starts and the log; the head
  starts when the pool next admits it). A queued Jin lane job writes a hold line of kind `lane`: `behind` is the running
  lane job holding its team's slot (empty when none), and `value` is its `lane_reason`. A lane job is never a class head,
  so no job is logged `behind` it, and a running lane job does not count as its team's last start in the class round-robin.
  Either job is forgotten, so it logs afresh when a hold next applies. The runner reads each warm lock once, and each
  job's port once, per decision for these lines, so the heads and holds come from one snapshot.
  The line is separate from the job file's `hold` field, which it does not change. A restart appends after the lines
  already there. At its first decision and then at most once an hour, the runner rewrites the file keeping a line
  while its ticket is still one of the runner's jobs (its job file is kept), or while the line is within
  `retention_hours`, whichever is longer. A line that is not a JSON object is dropped, and so is one with no numeric
  `time` whose ticket is not one of the runner's jobs. The rewrite goes to a temp file and is swapped in, so a reader
  never sees a partial file.
- **Starting the runner.** When no runner holds the queue lock, the clients request a start: they run
  `/bin/launchctl kickstart gui/<uid>/<label>`. They find the label from the installed plists in `~/Library/LaunchAgents`
  through `share/codeteam_buildq_labels.py`: a plist that runs this checkout's `bin/codeteam-buildq` on the queue, its
  queue being `CODETEAM_QUEUE_DIR` or else the checkout's `run/queue`; when several match, the first in name order (the
  runner lock lets only one serve the queue). Sessions run the team checkout's wrappers (its `bin/` is first on PATH),
  so that checkout's clients find its installed job; a worktree's own copy matches no plist and, without the override, starts
  nothing. launchd starts the runner outside the client's process tree and throttled
  scheduling context (Q-31, swift-host-slowdown). `zone-tool` waits for the lock and a fresh heartbeat;
  `codeteam-slot` waits for the lock. The tree walk never signals the runner or its intermediate ancestors and does
  not descend through the runner. A run job's own pid is signaled even if it is an ancestor, since a signal to a parent
  does not reach its children (decision 155 in v2/DECISIONS.md).
  Without `CODETEAM_BUILDQ_LAUNCH`, a client that finds no label starts nothing, and its reason names the queue and the
  LaunchAgents folder, says no installed launchd job serves it and names the override. Submitters fall back with
  `build queue unavailable` on stderr; `job wait` does not run the test. The override selects a launchctl substitute
  for any queue, given the label only when one was found; see `INTERFACE.md` for the test seam and errors.

Files: Q is `run/queue/` (0700, its files 0600); `run/queue.toml` (config, read at every decision), `run/queue-runner.json` (the runner's
heartbeat and state, with each team's running and waiting count under `teams`), `run/queue-history.jsonl`, `run/buildq-holds.log` (the hold log), `run/buildq-runner.log` (one reason line per runner end), `run/buildq.log` (launchd's output for
the runner).
The runner writes its heartbeat at the end of each decision, and also rewrites it every `CODETEAM_BUILDQ_TICK` while
one of the decision's writes waits for `Q/.lock`, so a decision slowed by that wait is not read as a dead runner (one
slow for another reason beats only at its end). The runner beats while its startup settle waits for `Q/.lock`, as it does during a tick. The wait lasts at most `CODETEAM_BUILDQ_LOCK_WAIT` seconds (1800 (30 minutes) by default; 0 or less gives up at once); the same bound applies to zone-tool's writes, which take the lock through `queue_lock`. A write that
gives up, or cannot take the lock, writes nothing and ends the decision as a raise, so the runner writes no job file
without `Q/.lock`. A decision that raises, including one whose lock wait gave up, writes no end-of-decision heartbeat,
and the next decision writes no wait beat, so a runner whose decisions keep raising, or whose `Q/.lock` is never let go,
goes stale, and clients build for themselves. A raise in one job's work, other than a lock stall, ends nothing: that
job sits out its own steps and the others go on. Every take of `Q/.lock`
through buildq's interface (`queue_lock`, and every queue update, including the slot client's exit record and owner
settle, its queueing write, own-turn claim and fingerprint stamp, and zone-tool's writes through `queue_lock`) waits at
most `CODETEAM_BUILDQ_LOCK_WAIT`; one that gives up raises `LockStall`. `queue_lock` itself writes no fault line: a
caller that records the give-up writes its own one lock-wait line, under its own tool name. The owner
settle, exit record, requeue write, retry's final settle, unused-job settle, queueing write, own-turn claim and
fingerprint stamp record one lock-wait fault line when they give up, naming whether the lock could not be taken or
the wait was exhausted and the job's ticket, if it has one, and leave the job unchanged. A queueing write that gives up writes no job: an `--always` call
exits 7, as does a call with `CODETEAM_SLOT_NO_FALLBACK=1`; a `ccjin` build is not run; any other build runs locally. A
stalled own-turn claim leaves the job queued, and a stalled stamp leaves the build unstamped. When the slot client waits for
admission or observes a joined job, a missing or unreadable runner beat,
including a boolean or non-finite beat, is treated as stale.

An `xcodebuild` information flag or a cargo `--version`, `-V` or `--help` before any `--` runs the tool at once.
A `ccjin prove` or `ccjin tests-for` carrying an info flag of SPEC v5.5 §1 (`--help`, `-h`, `--version`, `-V`), or a
prove carrying `--plan`, after the verb and before any `--`, asks only for information and runs at once, with no
admission and no slot. The info flags are the one set slot admission and the zone guard read (wtuv#37; ADR 0240). Every other `ccjin prove` waits for its Jin lane or long-lane turn, and `ccjin tests-for`
waits for its class turn, unless the caller already holds one.

A slot job is not judged by the hang rule. While the tool prints, the slot client updates the mtime of
`Q/<ticket>.log` at most once every 10 s so the runner sees the output. On each pass the runner checks running
slot jobs. If the tool has no child process and its last output (or its start if none) is `slot_silence_minutes`
old (`queue.toml`, default 20), the runner sends SIGKILL to the tool's process tree, never the job's own pid.
It requeues the job at the front, increments `requeued` and keeps `first_started`. With a live child silent that
long the runner logs `tool fault silent-live-child` once and the slot keeps running.

The wall limit runs from the first start. It is `slot_wall_minutes` (default 90), or `slot_g7_wall_minutes`
(default 180) for class `land` or `full` or a `--full` prove. Past that limit the runner kills the tool's process
tree and settles the job `broken` with fault `wall-time` and exit -9 (`killed by SIGKILL`). A gated `xcodebuild`
is exempt from the runner's silence rule, not its wall limit.

If `requeued` has risen since the slot client started the tool, the client treats the job as reaped whatever
state it now reads. It waits for its turn again and reruns the tool. If the queue is unavailable while it waits
again, the client reports `tool fault requeue-wait` and exits 75.

A gated `xcodebuild` runs as a child of the silence watch in `bin/buildq/slot/`, which copies its stdout and stderr through and
passes TERM, HUP, USR1 and USR2 on at once, and INT and QUIT after 2 s if the child still runs. When the child
prints nothing and its tree is under `CODETEAM_HANG_CPU_PCT` for `CODETEAM_XCODEBUILD_SILENCE` seconds (default 1200,
above moot's own 900 s idle watch so that fires first), the watch prints one `FAILED: <scheme>: xcodebuild printed
nothing for <M.m> min (...); last output: <line>` line on stderr, ends the tree (TERM, then KILL of what survives after
10 s) and exits 124 (the job records exit 124). A gated tool that holds a slot job runs as `run_tool.py`'s child, which passes TERM,
HUP, USR1 and USR2 on at once and INT and QUIT after 2 s. A gated call inside a runner job, or one with no job file,
execs the tool at once. A SIGKILL sent to the slot's own pid alone cannot be passed
on: the tool runs on, and the runner settles the job `done` with exit `"unknown"` (SPEC-build-job-exit §2.5).
Zone-tool runs, which Stage 1 and land's jobs use, are under the full rule in zone-tool and the runner's backstop on
run jobs.

**How a job ended.** A settled job file has `exit`: the process's exit code, minus N when signal N killed it, or
`"unknown"` when nothing could collect it (the job never started; the runner adopted a run job after a restart; a slot
job's `codeteam-slot` was gone without recording). `exit_reason` says `killed by SIG<NAME>` for a signal on a runner or codeteam-slot job (a zone-tool fallback job killed by a signal records the negative exit only, no reason), why for
`"unknown"`, and is null for a plain exit code. `reason` keeps its own meaning (why broken, fallback, hung). A broken
run job keeps its exit code (SPEC-build-job-exit §1). The runner does not overwrite a job already settled by another
writer. If its child is still alive, the runner keeps it under the hang watch and counts itself busy until the child
exits; it then collects the exit and forgets the child without changing the settled job or writing history. A child the runner adopted after a restart has no exit it can
collect: the runner finds its end by its pid alone (a pid that is gone, or was reused by a process that started later,
counts as ended), records nothing, and forgets it, so the job's settled `exit` stands.

A Jin 2 prove job that exits 4 is never requeued. SPEC v5.5 §1 sends Jin 2's exit 4 to creator, and it does not pass.
The job settles `broken` at once with its exit and the reason `ccjin prove exited 4: Jin's setup needs creator`, and
writes one §28 fault line for creator (ADR 0240 amendment 2). This holds for every prove on a `jin = 2` team, a
`codeteam-slot` job included: the slot client skips its exit-4 retry and its Ting wait, and the call ends with exit 4
and that reason, with or without `--json` (ADR 0240 amendment 3). A held prove settles its owner job `broken` with
that reason and writes one creator fault line on the queued, `--held-prove` and `--held --repeat` paths; if the owner is
missing, the fault line names the current directory. The exit recorder also records a Jin 2 prove exit 4 as `broken`,
not `done`, without writing a second creator fault line. The rest of this paragraph is about Jin 1 jobs only.
A Jin 1 `ccjin` job that exits 4 stays one job. It frees its slot, goes back to the front of its class, waits for Ting's
index holding no slot and settles once with its final exit. A `ccjin` slot job with `--json` in its arguments
never requeues on exit 4: stdout already holds Jin's one answer, so the client returns 4 at once.

`TingIndex.ready` runs `ccting status` with a 30 s limit. A timed-out poll counts as not ready and writes no line.
`wait_for_index` sets a deadline of `CODETEAM_BUILDQ_TING_WAIT` seconds (default 600). If Ting is still not ready
when a poll reaches that deadline, it writes one line, `tool fault ting-wait: Ting was not ready for <folder> after N s; running wide`,
and the job takes its turn and runs wide. A second exit 4 writes no second line.

Each write on the slot client's exit-4 retry path gives up after `CODETEAM_BUILDQ_LOCK_WAIT` seconds. If a write
gives up, the client ends the job `done` with exit 4 or leaves it `queued` or `running` for the runner to settle
`broken`. The retried run's own exit record is bounded by the same lock wait.

A Jin 2 prove job that exits 5 repeats once, as SPEC v5.5 §1 says of exit 5 (wtuv#58, xzpk#9 and #48; ADR 0240).
The job's `repeats` counts the repeat. A second exit 5 settles the job `broken` with the reason
`Work remains in <worktree>`. A `ccjin prove` the slot client runs itself has no queue job. That is a prove run at once
inside a held slot (`CODETEAM_SLOT_HELD`), or an admitted slot prove the client runs through `run_tool`. The slot client
gives a gated prove the same single repeat, and a second exit 5 ends the call with that exit and the same `Work remains`
line. A held prove with `--json` that exits 5 is not repeated: it returns exit 5 with Jin's single report. An ungated
prove on the held `--always` path is not repeated either. Otherwise a gated `ccjin prove` gets one repeat (ADR 0240
amendment 2). Each call is repeated at most once: the build queue is the one place the repeat happens, so a caller
does not repeat it again (ADR 0240 amendment 1). A held prove is not repeated by the slot client when its owner already
repeats: a Jin 2 run job or a slot job whose own command is a `ccjin prove`. The runner records Jin 2 status for every
run job at start and uses that recorded status while settling it, even if the manifest changes during the run.

A ccjin run job is settled by its process's exit alone: no record is read and no history line is written. Exit 0 is `done` with result `PASS`, exit 1 is `done` with result `FAIL`. Apart from the retries above, any other exit or a kill by signal is `broken`, with the reason "ccjin gave no pass or fail verdict (an exit other than 0 or 1, zone-tool's no-check code among them, or a kill by signal)", and keeps its `exit` and `exit_reason` as above. A job the runner adopted after a restart is `broken` with exit `unknown`; when its log, after its `log_offset`, holds Jin's JSON report with an exit, the reason is `Jin's report gave exit N[; refusal: R][; M tests remaining].`; otherwise it is `ccjin prove gave no exit of its own (exit unknown).` The job is not requeued, and an in-flight prove restarts on Jin (`jin2`) as before. A ccjin job stopped by the hang backstop is `broken` with its `hung:` reason, as for any run job. A ccjin job whose write stalled or whose work kept raising also settles by its exit once its process is over.

## Bounded process-table reads (ps-bounded, Omega ps pile-up)

Buildq's own `ps` reads for runner reconcile, slot watch sampling, the watchdog's `runs` and `busy_land_clones`,
and the throttle have a timeout of 5 s. The process runner kills the process group on timeout and reaps the child if
it exits. A timeout or survivor gives an unknown answer. On unknown, the runner leaves a live running slot job
unsettled and tries again at the next decision; the watchdog's `runs` treats the job as not running its tool, while
`busy_land_clones` treats the affected stage as busy for every team. Shared's process-tree reads have their own
10-second timeout and optional survivor guard (SPEC, Interface: what other zones may rely on). The per-path guard below does not cover those shared reads.

When a `ps` child survives SIGKILL, its record is written to `<queue>/ps-survivor-<path>.pid` (path is `runner`,
`slot`, `watchdog` or `throttle`), and that path starts no new `ps` while the survivor lives. The record holds
`<pid> <start epoch second>`, or `<pid> -` when the survivor's start time cannot be read; then the record's own write
time stands in as the start bound. The guard blocks a new `ps` only while that pid is alive and started no later than
the recorded second. A reused pid or a malformed record, including an old bare-pid record, is cleared when possible;
a file read error leaves the guard without a survivor to check.

When `descendants` raises `ProcessError`, the runner skips that slot-deadline decision and the slot watch uses an
empty descendant list. When `kill_tree` raises, the runner carries on; the slot watch tries SIGTERM on the child
directly. Each caught `ProcessError` in these runner and slot-watch paths writes one stderr line,
`buildq: <site>: pid <pid>: <error>`, with whitespace in the error collapsed.

`codeteam-throttle` runs from cron every minute. It does nothing when the 1-minute load is below the core count. It
makes the queue folder if needed and holds `<queue>/throttle.lock`, so two runs never overlap. It puts
`/bin:/usr/bin:/usr/sbin:/sbin` ahead of the inherited PATH.

## Install (Bob, not run here)

`codeteam-buildq install` writes the runner's launchd job from this Mac's home and the checkout it runs from, and loads it. Before writing anything it boots out the `com.bob.codeteam-buildq` job, whatever it runs, then every other `com.bob.` job whose plist in `~/Library/LaunchAgents` runs this checkout's `bin/codeteam-buildq`, whatever its label suffix (such as `com.bob.codeteam-jj-buildq`), found by program path through shared's `old_prefix_labels`, each through shared's `retire_old_label`, which removes every plist in `~/Library/LaunchAgents` whose Label is that label, under whatever file name it has, and `<label>.plist`, whether or not its bootout worked; a `com.bob.` job with another suffix that runs another checkout's program is left alone. While launchd still has any of those jobs loaded it writes no plist, names the label and exits 1. Otherwise it creates `~/Library/LaunchAgents` and `<checkout>/run` if missing, writes `~/Library/LaunchAgents/<LABEL_PREFIX>.codeteam-buildq.plist` (`LABEL_PREFIX` of `share/codeteam_runner_jobs.py`, now `com.codeteam`) and loads it through shared's reinstall; when the reinstall gives a reason (the bootstrap fails, or the old job is found loaded again) it removes the new plist, prints the reason and exits 1. Nothing is kept in `share/`: the plist is generated at install, never copied.
The job runs the interpreter that ran `install` (3.11+) on `<checkout>/bin/codeteam-buildq` with `--standby`, with KeepAlive, RunAtLoad, ProcessType Interactive and no `WorkingDirectory` and no `CODETEAM_QUEUE_DIR`, so it serves that checkout's `run/queue`; standby waits for the runner lock. `PATH` (`~/.cargo/bin:/opt/homebrew/bin:~/.local/bin:/usr/bin:/bin:/usr/sbin:/sbin`) and `HOME` are written from the machine home as absolute paths, and stdout and stderr go to `<checkout>/run/buildq.log`. That file holds only what the runner prints. The runner's own per-line log is `<queue>/../buildq-runner.log` (1 MiB, then rotated to `.1`; when it cannot be written, `$TMPDIR/codeteam-buildq-runner.log`, then stderr). Every way the serving runner ends writes one reason line there: `exit: signal <n> <NAME>, sender unknown, ppid=<p>` for SIGTERM, SIGHUP or SIGINT, including a `--standby` runner still waiting for the runner lock, exiting 128+n (143, 129, 130); `exit: <Type>: <message>` for a startup or uncaught error, with a startup error exiting 1 with its traceback and an uncaught error propagating; `exit 0: idle` or `exit 0: once`; and `exit 0: runner lock held by another runner` when a runner started without `--standby` finds the lock held. The signal line's `ppid` is `none` when the runner's parent cannot be read. A failure to write the line never changes the exit. Run it from the checkout the team runs from; installing again replaces the job, which stops the runner while the job reloads.
The clients find the job by its ProgramArguments, not its label, so they serve under any label whose plist runs this checkout's `bin/codeteam-buildq` on the queue. With `CODETEAM_BUILDQ_LAUNCH` unset and no plist that serves the queue, the
clients find no label and refuse without calling launchctl, their reason saying no installed launchd job serves the
queue; with the plist there but not bootstrapped, launchctl answers 113 ("Could not find service") and the reason
says the job is not loaded, naming `<agents>/<label>.plist`. Either way a build falls back to running locally unless it needs a `ccjin` slot. A test or check zone-tool runs never does: its fallback goes through `codeteam-slot --always` (Fallback, above; ADR 0231).
A waiter finding the runner dead attempts to start it again.

The watchdog reads land, recheck and validate jobs under either prefix: the `com.codeteam` job decides whenever launchd answers for it, and the `com.bob` job is read only when it does not (or, for `runs_from`, when the `com.codeteam` plist does not read). `codeteam-watchdog install`, before writing anything, boots out the `com.bob.codeteam-watchdog` job, whatever it runs, then every other `com.bob.` job whose plist in `~/Library/LaunchAgents` runs this checkout's `bin/codeteam-watchdog`, whatever its label suffix, found by program path through shared's `old_prefix_labels`, each through shared's `retire_old_label`, which removes every plist in `~/Library/LaunchAgents` whose Label is that label, under whatever file name it has, and `<label>.plist`, whether or not its bootout worked; a `com.bob.` job with another suffix that runs another checkout's program is left alone. While launchd still has any of those jobs loaded, it writes no plist, names the label and exits 1. Otherwise it creates `<checkout>/run` if missing, writes its plist and loads it through shared's reinstall; when the reinstall gives a reason (the bootstrap fails, or the old job is found loaded again) it removes the new plist and exits non-zero (a missing job or file is not an error).
