# 0204: validation and land-check take the host's capacity queue

- **Date:** 2026-12-23
- **Status:** accepted
- **Who decided:** Bob, via creator at 19:01 (Q-dan-validation-slots, relayed by Orc-Dan #46575). Orc-Dan asked the
  question (18:51), on creator's request that the queue repair cover validation (#46450). The designer wrote the spec
  lines.

## Bob's ruling

"throttle validation. The existing capacity queue applies on the execution host to automatic validation and
land-check, local and remote, with the host budget shared by Dan 1.x and 2.x. Concurrency and reservations stay, there
is no machine-wide lock, an allocation is inherited once through nested tools, queue wait is kept separate from
runtime, and there is no unqueued fallback."

## What changed in the spec

- **SPEC v5.5 §10 (Stage 7), new bullet under step 1, "Validation takes the host's queue".** Every automatic
  validation run and every land-check, on a local or a remote tier, takes its allocation from the capacity queue of
  the host it runs on. That host's one budget serves Dan 1.x and 2.x together. The queue's concurrency and reservations
  stay. The run takes one allocation, which every nested tool inherits, so no nested call asks again. The run's queue
  wait is recorded apart from its run time, and a run never starts outside the queue.
- **`zone/docs/build-queue.md`, new paragraph "Validation takes a slot".** The same rule, from the queue's side.

## What it replaces

D614 (Bob, 2026-11-20), quoted at `lib/dan/landing/validation/check.py:46-47`: "No machine-wide lock: each repo's
local suite starts when it has a commit to validate". Its intent stands: there is still no machine-wide lock, and
suites of different repos never wait on a lock for each other. What changes is that a validation run is no longer
outside the queue. It takes a share of the host's budget, so several suites can run side by side up to that budget,
and the rest wait in turn.

## Why

- **Load.** Validation and land-check ran beside every gated build and test on the same host, with nothing counting
  them. A busy host then ran its builds and its validation at once, and slowed everything on it.
- **The queue already does this.** The budget, the classes and the reservations decide every other build and test.
  Validation joins the same decision instead of getting a second mechanism.
- **Speed and test kinds are untouched.** A test still proves an outcome, never how fast (rule 11). Queue wait is kept
  apart from run time, so a run's wall time still shows what the run itself took.

## Options not taken

- **A machine-wide lock** (one validation at a time). D614 refused this, and Bob's ruling keeps it refused.
- **An unqueued fallback** when the queue cannot be reached. Bob ruled there is none: a run that cannot get its
  allocation waits or reports, and never starts outside the queue.

## Also in this change: §33 step 9 (Codex quota stalls)

**Who decided:** the designer, answering loop #46567 (#46593-46595).

The bullet "Where the provider reports limits" is removed. Dan reaches Codex only through the host proxy, where every
`rate_limits` field is null (capture D3). Loop does not read `rate_limits` at all. A quota stall is read only from the
provider's limit error, as the remaining bullet says.
