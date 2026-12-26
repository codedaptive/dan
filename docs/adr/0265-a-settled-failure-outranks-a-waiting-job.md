# 0265: In a zone-test-one fan-out, a settled failure outranks a job still waiting

- **Status:** built in qwyutrylkomqmnwosqxmnlyyutxulluq.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed 2b480496 (fanout-exit-fail-vs-waiting, #54034),
  taking zonetool's pick (a) and widening it from FAIL to every settled non-zero exit.

## What changed in the spec

zone/docs/SPEC.md, the zone.mk paragraph, gains the fan-out exit rule:

- The exit comes from the parent's job and each crate's job, in that order.
- A settled non-zero exit (1, 3 or 8) outranks a job still waiting (4). make takes the first settled non-zero exit in
  order. A waiting 4 is the exit only when nothing settled non-zero.
- A settled parent's verdict is its own exit.
- Every `WAITING: zone-tool job wait <ticket>` line still prints, last.

## Why

- **A known failure is actionable now, and a wait is not.** Exit 4 tells the caller to come back later. A caller that
  gets 4 while a crate has already failed waits for nothing and only then learns of the failure. With the FAIL's exit,
  the caller can start the fix at once, and the WAITING lines still name the jobs to collect.
- **It matches ccjin's ordering.** ccjin's exit codes put a failed check (1) ahead of every check that was not proven
  (3, 4, 5, 6). The fan-out follows the same order, so a caller reads both tools the same way.
- **Widened to every settled non-zero exit.** A broken job (3) or a no-check answer (8) is settled too, and the same
  reasoning holds. Naming FAIL alone would leave the next pair open.
- **Neither 1 nor 4 is a pass** (SPEC v5.5 §1: missing evidence never counts as a pass). This chooses only which
  non-pass the caller sees first.

## Option not taken

- **(b) The first non-zero exit in order.** Whether the caller learns of a settled failure would then depend on crate
  order: a waiting parent would hide a failed crate behind it.

## Amendment 1 (2026-12-25): the wait returns at the first settled failure

- **Who decided:** the designer, on Orc-Dan's decision needed wait-all-settled-fail (e9fc3909, #55118), from Kong on
  zonetool qwyutryl (17f533372), taking Orc's pick (a).
- **What changed (zone/docs/SPEC.md, the zone.mk fan-out paragraph).** `zone-tool job wait-all` returns as soon as
  any job settles non-zero (1, 2, 3 or 8). It reads each other job once, prints a settled job's output, and prints a
  WAITING line for each job still waiting. The jobs run on. With no settled non-zero exit, it returns when every job
  has settled or the deadline passes. As built, it waited on each ticket in turn and returned only after the last.
- **Why.** The reason this ADR gave for the exit order holds for the wait too: a known failure is actionable now, and
  a wait is not. Ordering the exit right but returning it only after the slowest job ends still makes the caller wait
  for nothing. Ending the wait loses nothing: no job is stopped, and each WAITING line names a job to collect.
- **Option not taken.** (b), as built: return after every wait ends. It delays a known failure by up to the whole
  deadline.

## Amendment 2 (2026-12-25): a job whose wait answers 4 early is not watched

- **Who decided:** the designer, on Orc-Dan #55729 (zonetool #55719, Kong sev 1), taking zonetool's, Kong's and
  Orc's pick.
- **What changed (zone/docs/SPEC.md, the zone.mk fan-out paragraph).** Amendment 1's "every job has settled" is now
  "every watched job". A job whose own wait answers 4 before the deadline is not watched: the runner is not
  responding or could not start, or the job is gone and its grace has not run out. It counts as still waiting, and
  its WAITING lines print. So wait-all can return before every job settles and before the deadline, as the code
  already does.
- **Why.** That answer means nothing will settle the job soon. Watching it would hold the whole fan-out to
  `ZONE_JOB_WAIT` (1740 s in a session) on a ticket no runner will take, and the caller would learn nothing more
  at the end. Ending the wait loses nothing: the job is not stopped, and its WAITING line names it for a later
  `zone-tool job wait`.
- **Option not taken.** Keep watching until the deadline. It costs up to 29 minutes per fan-out with a dead runner,
  for the same answer.
