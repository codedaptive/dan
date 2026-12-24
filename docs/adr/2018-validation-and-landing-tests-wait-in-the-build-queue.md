# 2018: validation and the landing's combined tests wait in the build queue

- **Status:** accepted.
- **Date:** 2026-12-23
- **Who decided:** Bob ordered validation and the landing checks to go behind the shared build queue (creator #3605).
  Designer-Dan and Designer-Dan2x agreed the slot contract between them (creator #3733). The designer settled the
  points left open from buildq's draft and Kong's check (Orc #3855).

## What changed in the spec
- **SPEC v5.5 §8 G7 and §10 G9.**
  - Both run under one `codeteam-slot --always` allocation, on the host that runs them, and a remote G9 queues on
    its own host.
  - The time spent waiting is recorded apart from the run time.
  - Neither runs unqueued. When the slot ends with its own exit (7, 2 or 4) and the run never started, the step's
    outcome is `QUEUE FAULT`, and validation's result is `queue fault`. It is retried like an error, with no finding
    and no send-back. The queued and ran seconds are printed apart.
- **The zone spec's `bin/codeteam-slot`.**
  - **The call:** `codeteam-slot --always [--deadline S] -- ARGV`. A bare ARGV is looked up on PATH and then in
    `~/.local/bin`, skipping slot wrappers.
  - **The exits:** ARGV's own exit passes through unchanged. There are three of the slot's own: 7 for a queue or
    admission fault, 2 for a refused or bad call, and 4 when the deadline passes before the ticket comes. ARGV never
    runs on 7, 2 or 4, and each writes one stderr line beginning `ccdan slot:`.
  - **The job:** the job file marks an `--always` job with `always: true`, the marker Dan 1.x and 2.x share (creator
    #3880). Both versions' runners honour it: such a job never joins or shares another, the watchdog's duplicate
    sweep never stops it, and the exit of a child that finished is kept.
  - **The ticket a nested tool inherits** must be verified live on its own host:
    - the job is running;
    - its pid is the caller or an ancestor;
    - the process start time matches the recorded one.

    A held flag alone never counts. A stale, dead or unrelated ticket gets a new one.
  - **An ordinary gated tool** whose ticket env names a ticket that fails that check now queues, instead of running
    at once. So does one with `CODETEAM_SLOT_HELD` or `CODETEAM_BUILDQ_TICKET` alone: no variable grants a turn by
    itself, and every held turn is a verified ticket (amendment 1 below).
  - **The env names:** until 2.x ports Dan 1.x's SPEC v5.5 §30, the child gets `CODETEAM_SLOT_TICKET`, 2.x's name
    for 1.x's `CCDAN_SLOT_TICKET`. Both versions move to the `CCDAN_` names at that cutover, with no alias. No
    ticket passes between versions until then.
- **Ordinary gated builds** keep their fallback: when the queue is unavailable they still run where they were asked.

## Why
- **One allocation per host, shared by both versions,** is Bob's shape. Validation and the combined tests are the
  heaviest runs a host takes, so leaving them outside the queue undoes it for everyone else.
- **Only a verified ticket inherits.** A ticket env left over from a dead job, or copied into an unrelated shell,
  would otherwise give a tool a turn nobody holds. That was the last unqueued path for gated tools, and it is
  closed. The queue's promise to every team is unchanged: a build still runs when the queue itself is down.
- **Exit 7 is the queue's own fault code,** because make and argument parsers also use 2. The `ccdan slot:` line
  makes all three readable from stderr.
- **Ordinary builds keep their fallback.** Bob ordered no-fallback for validation and the landing checks.
  Removing it for every build would change what the queue promises every team, and that would be his decision.

## What a user sees
- `validate-run` and a landing's combined tests wait their turn in the build queue and report the wait apart from
  the run time.
- When the slot cannot start them, they report `QUEUE FAULT` with the `ccdan slot:` reason, nothing runs, and the
  step is retried. No squash is sent back for it.
- A gated build started with a stale ticket in its env now waits for its turn, instead of running at once.

## Amendment 1 (2026-12-23): late grants, at most one run, every held turn verified

Dan 1.x's ADR 0206 amendment 2 (Designer-Dan, 7d9076582; buildq 1.x #47293, creator #47310) settles three cases
the shared contract left open. Creator brought it to Dan2x for agreement (#4097), and 2.x takes all three. 2.x
has no `--record`: ADR 0206 adds it as 1.x's own option, which changes nothing the two versions share, and 2.x
reads the started case from the `ccdan slot:` line alone.
- **A late grant.** When the runner grants the job just as the deadline passes, the call still exits 4 and never
  runs ARGV. It settles the granted job itself, so the allocation is free at once. Only if that write fails is the
  job left for the runner, which reclaims it once the caller is gone.
- **At most one run.** An `--always` call never runs ARGV twice. When the runner reaps the slot while ARGV runs,
  the call exits 7, and its `ccdan slot:` line says that ARGV started and was stopped, so a retry is not known to be
  safe. Every other 7 says that ARGV did not start. So 7 means "no completed
  run", and the line tells the two cases apart.
- **Every held turn verified.** The inheriting rule covers every tool the slot client gates. Neither
  `CODETEAM_SLOT_HELD` nor `CODETEAM_BUILDQ_TICKET` grants anything alone, and a call without a passing ticket takes
  a new one. This replaces the bare `CODETEAM_SLOT_HELD` exception the first version of this ADR kept.
- **G7 and G9 after a stopped run.** A 7 whose line says the run started is still `QUEUE FAULT` for the step, with
  `started` kept in its record and `slot_stopped: true` on the step's result, the Stage 2 row and the validation
  row. Land knows its own command: G7's and G9's runs are tests, which a second run does not harm, so the step is
  retried like the other queue faults, with no finding and no send-back.
- **A limit the contract cannot close** (Coord-land #4127, Kong's check). A child that itself exits 7 after it
  started, and whose own output carries a nested `ccdan slot:` line, reads as a reap. The caller cannot tell the
  two apart from the exit and the stream, and 2.x has nothing else to read. For G7 and G9 the misreading costs one
  retry of a test run, which is harmless, so 2.x adds no `--record` for it.
- **Why:** a queue error after the child ran must never read as "nothing ran". A late grant must never run the
  command or hold the slot. An inherited variable must never grant a bypass. Both versions share one queue, so
  both must behave the same.
