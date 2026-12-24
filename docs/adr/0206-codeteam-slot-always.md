# 0206: `codeteam-slot --always`, the slot contract Dan 1.x and 2.x share

- **Date:** 2026-12-23
- **Status:** accepted
- **Who decided:**
  - Designer-Dan and Designer-Dan2x agreed the contract through creator (#46627, #46648, #46655), on Orc-Dan's
    request (#46614, #46620) and buildq's 1.x note;
  - the `--record` file is the designer's answer to Coord-land #46684.

## What changed in the spec

`zone/docs/build-queue.md` gains the paragraph "`codeteam-slot --always`: one command under one allocation". It
covers:
- the call;
- exits 7 (queue fault), 2 (refused or bad call) and 4 (deadline), each with one `ccdan slot: ` line, and the child's
  own exit passed through;
- inheritance only of a verified live ticket (running, held by an ancestor, matching process start time);
- the deadline counting queue wait only;
- the `--record FILE` result;
- remote calls inside ssh;
- the `CCDAN_` names under SPEC v5.5 §30.

This is the allocation that SPEC v5.5 §10's "Validation takes the host's queue" (ADR 0204) uses.

## Why

- **Exit 7, not 2.** Dan2x pointed out that 2 is also a usage error, so a queue fault needs its own code. The
  `--always` form was not live yet, so the change cost nothing. Tool-check's exit 2 for a missing `codeteam-slot`
  (hotfix B, e31b54eb9) belongs to tool-check, and it stands.
- **A ticket, not a flag.** A flag in the environment can be inherited by anything. A running job held by an ancestor
  whose start time matches cannot be faked by a reused pid. A ticket that fails the check is not refused. The call
  takes a new one, so a stranger's allocation is never borrowed and nothing deadlocks.
- **Names.** Bob's §30 ruling allows no old name to be read, so both versions use the `CCDAN_` names. Until 1.x's
  cutover, the two queue keys in each manifest point to one folder, which creator has set up and verified (#46655).
- **`--record` rather than a stderr line** (Coord-land #46684 picked a line after the child exits). A line on every
  successful run would break two agreed points:
  - the child's stderr passing through unchanged;
  - the rule that a `ccdan slot: ` line means ARGV did not run.

  Reading the job file from inside the child was Coord-land's second choice. That would reach into the queue's own
  data, around its interface (house design rule 2). A file the caller names keeps the streams and the exits as
  agreed, and gives the caller its own queue wait apart from its run time. It is an added option, and it changes
  nothing Dan2x agreed.

## Options not taken

- **Dan2x's held-request flag.** No request flag is read, because the `--always` form is the request and the ticket
  is the authority.
- **A ticket handed between the versions before the names align.** Each version takes its own ticket until then,
  and both are counted against the host's one budget.

## Amendment 1 (2026-12-23): the job-file field `always: true` (creator #46903)

Dan 2.x marks such a job with the boolean field `always`. Both versions' runners now read the same field, so a job
either version writes is spared from joining, sharing and the duplicate sweep by both runners. Before this, the spec
named the behaviour but not the field. Buildq proves the field in both directions, and land's one mixed proof covers
the two runners on one queue.

## Amendment 2 (2026-12-23): late grants, at most one run, and every held turn verified (buildq #47293, creator #47310)

Buildq's hotfix 5070e4abe met three cases the contract left open. Creator's review set the bar: a queue error after
the child ran must not imply a safe retry; a late grant never runs the command and is reclaimed; an inherited
variable alone never grants a bypass.

- **A late grant.** The runner may grant the job just as the deadline passes. The call still exits 4 and never runs
  ARGV. It settles the granted job itself, so the allocation is free at once. Only when that write fails is the job
  left for the runner, which reclaims it as `SLOT_GONE` once the caller is gone. This takes buildq's pick and adds
  the settle, so a granted slot is not held until the runner's next pass.
- **At most one run.** The runner reaps a slot that printed nothing for its silence limit with no live child, and
  kills what is left (`runner_hang.py`). So a reap can stop an `--always` ARGV partway. The hotfix then waited for
  the turn again and ran ARGV a second time, or exited 7 when that wait failed. Both broke the contract: a second
  run is two commands under one call, and a 7 after a run read as "nothing ran". Now the call never runs ARGV twice.
  On a reap it exits 7, and its line says ARGV started and was stopped, so a retry is not known to be safe. With
  `--record`, `started` is set. Every other 7 says ARGV did not start. So 7 means "no completed run", as buildq
  proposed, and the line and the record tell the two cases apart. The gated tools' requeue and rerun is unchanged.
- **Every held turn verified.** `client.py` passed any gated tool on `CODETEAM_SLOT_HELD` alone, and every gated tool
  but `ccjin` on `CODETEAM_BUILDQ_TICKET` alone. The contract's inheriting rule (a verified live ticket, never a
  flag) now covers every tool the slot client gates. Neither variable grants anything alone; a call without a
  passing ticket takes a new one. This is buildq's order. It closes a bypass older than `--always`, which the hotfix
  left as it was.

The exits, names and record fields Dan2x agreed are unchanged. The late-grant settle and the single run are
behaviour Dan2x's `--always` must match, so creator takes this amendment to Dan2x for agreement before rollout.
Buildq's rows: a late grant runs nothing and leaves no running job; a reap during ARGV exits 7 with the started line,
runs ARGV once and leaves no queued job; and a gated tool with the held variable alone or an unverified ticket takes
a new ticket.

## Amendment 3 (2026-12-23): a wall-time stop, and the settle's bound (Coord-buildq #47765)

Buildq's hotfix 91ba85bbc met two cases amendment 2 left open.

- **A wall-time stop is a reap.** `runner_hang.py` also stops a slot that runs past its wall time: it settles the
  job broken with exit -9 and kills its children. An `--always` call then returned -9 with no `ccdan slot: ` line,
  which by the contract reads as ARGV's own exit. A kill by the runner is not ARGV's exit, and the caller cannot
  tell it from one. So it is handled as a reap. The call exits 7 and never runs ARGV again, and its one line says
  ARGV started and the runner stopped it at its wall time. With `--record`, `started` is set. This is buildq's
  pick. A gated tool's wall-time stop is unchanged.
- **The late-grant settle keeps the lock-wait bound.** The settle waits up to `CODETEAM_BUILDQ_LOCK_WAIT` (30 s by
  default), not the call's deadline. The deadline counts queue wait only, and a settle with no wait would fail on
  any contention and leave every contended late grant held until the runner's next pass. The cost is that exit 4
  can come up to the lock wait after the deadline. ARGV still never runs, so nothing in the contract breaks. This
  is buildq's pick, now stated in build-queue.md.

The exits, names and record fields are unchanged. The wall-time case is behaviour Dan2x's `--always` must match, so
creator takes it to Dan2x with amendment 2. Buildq owes a row: a wall-time stop during ARGV exits 7 with the started
line and runs ARGV once.

## Amendment 4 (2026-12-24): a ticket with no start time (Orc-Dan #48415)

A `zone-tool job submit` fallback job records no start time, so `held_ticket` verified it on its pid alone, and a
reused pid could pass. The contract already required the start time to match the one the job recorded, so no
recorded time could never match. That makes the code a defect, not a gap in the contract. Inheriting now says it
plainly: every job marked `running` records its start time, the fallback included, and a ticket with none is
never verified. This is Orc-Dan's option (a). The other way, accepting a pid alone for a fallback job, would bring
back the reused-pid pass that amendment 2 closed.

## Amendment 5 (2026-12-24): the fallback's stamp, and one `pid_started` (shared #48456)

Amendment 4 said every running job records its pid's start time. Shared showed it could not be built as written:
- A fallback job's pid moves from the zone-tool submitter, at the claim, to its detached child, once the child
  starts. A stamp taken at the claim does not bound the child. `pid_alive` counts a pid as the job's only when the
  process started no later than the stamp, plus 1 s (`proc.py:276-277`), so a child forked more than a second after
  the claim would be read as a reused pid and the job settled broken. "None for a fallback job" was that guard.

**The decision: a child-start stamp, `pid_stamp`.** The fallback writes it in the same write as each pid, taken
after that process started: at the claim for the submitter, after the spawn for the child. `pid_started` reads it
for a fallback job. A held ticket and the gone check then verify a fallback job as they verify any other, with no
wider slack. A wider slack (shared's other option) would widen the window a reused pid can pass in, for every
fallback. A fallback job written before the field has no stamp: it is never a verified ticket, and the gone check
judges it on its pid alone, as before. The cancel row in `zone/docs/SPEC.md` now names only unstamped jobs.

**One `pid_started`** (house design rule 1). Shared found three copies: `dan.model.pid_started`, which nothing in
production imports, buildq's `lib/dan/buildq/pid_started.py`, which every live caller uses, and zonetool's
`program/zone.py:59-61` for cancel. A change to one copy changes nothing the others decide. So the function lives
once, in the lowest library every caller reaches. The other copies are removed, and their callers repoint, in the
same batch as the `pid_stamp` change, so no caller judges a fallback job by an old rule.

## Amendment 6 (2026-12-24): two predicates, alive and gone (shared #48691)

Kong asked whether the spec meant one liveness predicate or two. An unstamped fallback job has two answers: it is
never a verified ticket (amendment 4), and the gone check judges it on its pid alone (amendment 5).

**The decision: two, on purpose.** They answer different questions, and a wrong answer costs a different thing.
- **Alive** decides whether a caller may take or keep a ticket, count a twin or the same build as running, or skip a
  run. A wrong yes lets a reused pid hand out a queue turn or suppress a build, which is the pass amendment 2
  closed. So it is strict: `dan.model.job_alive(job, pid_alive)`, true only for an int pid with a start time from
  `pid_started` and that pid alive from that start. Shared built it at ddb598134. Every alive check of that kind
  repoints to it, including `same_build_running`, which stops counting an unstamped slot job as alive on its pid
  alone.
- **Gone** decides whether the runner settles a running job broken. A wrong yes breaks live work, and its tree's
  turn with it. So it errs toward alive. For a stamped job it is exactly `not job_alive`. An unstamped fallback,
  written before `pid_stamp` existed, is gone only when its pid is None or not alive. `runner_reconcile.py:133` keeps
  that rule and is not repointed. It has no other caller, so it stays the runner's own (house design rule 1).

The two differ only for a fallback job written before the field. Such jobs end as the ones in flight finish, so the
difference ends with them.
