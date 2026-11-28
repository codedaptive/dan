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
  `job wait`, `job status`), so a shell command can stop waiting while the job remains queued or running; killing the
  shell does not stop a run started by the runner. A gated build through `codeteam-slot` is a job file too, but it waits for its turn inside the caller's
  shell and then runs as that shell's child, as before the queue.
- The runner can die and come back at any time and settle every job from the files; no job runs twice.
- The queue never fails a build: when it is unavailable (any fault, no runner, or a hung runner), the build or test runs
  where it was asked, and says so. Exception: when the runner is not responding and a job is already running in the same
  worktree and port, a job submitted with --wait waits for it, up to --wait, and then runs where asked (exit 4, still queued, if --wait runs out first); without --wait it stays queued
  for the runner and says so (moot fact 23be531d, `codeteam-jj build queue fallback beside a running job`, Orc-Codeteam-jj
  2026-11-22). The fallback scans the queue outside its lock, so a job submitted after that scan and started by
  the runner before the lock is not seen: the fallback can start beside it, and both run in that worktree and port
  until one ends. The window for such a start is about one scan (~3 s), the mirror of the runner's own gap
  (Orc #13947). The live-queue runner starts through launchd outside the client's process tree,
  so killing a build's process tree cannot kill it.
- A repeat on unchanged code (the folder's files) is answered from its record without queueing. A folder moved from
  another workspace stays stale until a jj command in it updates it; zone-tool reads with `--ignore-working-copy`, so
  it refuses to answer or test for a stale folder (exit 5; INTERFACE.md, `zone-tool test`: test records).
- A type-check that could not run (its command exited 5, such as a full build queue or a cctao that could not start) is
  never reported as a code failure: zone-tool keeps no check result and exits 7 (COULD_NOT_RUN), from `job submit` and
  `zone-tool check` alike; 5 stays REFUSED.
- Interface: `INTERFACE.md`. How the queue works: `build-queue.md`. Its decisions are 134-160 in
  `v2/DECISIONS.md`, and its acceptance results are in `v2/RESULTS.md` (Bob's orders #1243, point 3).

## Zone moves after a publish

- A zone whose move onto base failed, a divergent squash included, stays listed for retry and is moved again at each
  queue-run pass that gets past its restart and position checks, until it moves. The orchestrator hears of a failure
  when the record does not already hold that same failure for the zone, so a repeat on the next pass is silent.
