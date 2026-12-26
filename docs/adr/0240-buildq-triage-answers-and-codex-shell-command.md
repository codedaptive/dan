# 0240: The buildq triage answers, and Codex's shell_command

- **Status:** accepted.
- **Date:** 2026-12-24
- **Who decided:** the designer, on Coord-buildq #50049 (its 22 rows in the buildq ledger, from the 12-24 findings
  triage) and Coord-hooks #50046 (tptsnkur#110).

## What changed in the spec

zone/docs/build-queue.md:
1. **The join key holds the working directory, for every tool** (wtuv#116). A second submit joins a queued one only
   with the same command, worktree and working directory.
2. **A queued slot job's gone submitter is settled by the gone rule** (wtuv#112), which for a stamped job is
   `not job_alive`. There is no second pid check.
3. **Exit 5 repeats once** (wtuv#58, xzpk#9, #48). A second exit 5 settles the job `broken` with
   `Work remains in <worktree>`. The queue job is the one place the repeat happens. This replaces "up to 3 times".
4. **One info-flag set** (wtuv#37). `prove` and `tests-for` with `--help`, `-h`, `--version` or `-V` after the verb and
   before `--`, or a prove with `--plan`, run at once with no slot. This is the same set slot admission and the zone
   guard read under SPEC v5.5 §1.
5. **The team guarantee and the quick lane are not bound by `DEV_CCJIN_SHARE`** (xzpk#2).
6. **A ccjin call refused because the queue cannot take it** prints `build queue unavailable (<why>); not run`
   (xvvk#59).

SPEC v5.5 §33 step 5: Codex's `shell_command` is a documented limit, like `write_stdin`, until a capture shows
PreToolUse firing for it (tptsnkur#110).

## Why

- **The working directory.** The same argv run from another folder can be another command, for example a cargo call
  in another crate. Joining it would hand a caller another command's output and exit.
- **The gone rule.** build-queue.md already makes the gone rule the one judgment that settles a job, and for a
  stamped job that rule is `not job_alive`. A second pid check would be a second copy of the rule (house rule 1).
- **Exit 5.** SPEC v5.5 §1 says the gate repeats the same command once, and a second exit 5 fails it.
  build-queue.md's three repeats were a second rule for the same exit. With the repeat in the queue job alone, a
  caller never repeats on top of it.
- **The info flags.** ADR 0211 amendment 5 made the set one, read by admission and the guard. build-queue.md had
  named two flags of it.
- **The dev share.** The guarantee's own line already says the ceilings and the reservation do not apply to it. The
  dev share is a reservation of `ccjin` slots, so it does not apply either.
- **The refusal words.** A refused call ran nothing. Saying `not run` beside the queue-fault words lets a reader tell
  the refusal from a check that failed and from a fallback that ran.
- **`shell_command`.** Step 5 already makes a tool PreToolUse does not fire for a documented limit. There is no
  capture showing it fires, so there is nothing to map.

## Not changed

- **An all-skipped proof stays `SKIPPED` and never passes** (wtuv#59, xzpk#49, zone/docs/SPEC.md's record table, ADR
  0170). It is not settled as `NO TESTS`, since zone-test-status counts `NO TESTS` as a pass. A skipped row never
  counts as a run (xzpk#50).
- **Land's guarantee against the dev share at 2 slots** (xzpk#8) is held for Bob as a next-review item. It stays as
  built meanwhile.

## Amendment 1 (2026-12-25): a held prove call gets the same single repeat

- **Who decided:** the designer, on Coord-buildq #55318, from Kong's sev 1 tkmsnrvz#81 (slot/client.py:135), taking
  buildq's pick.
- **What changed (build-queue.md, the exit 5 paragraph).** A `ccjin prove` run at once inside a held slot has no queue
  job, so the slot client repeats it once on exit 5. A second exit 5 ends the call with that exit and the `Work
  remains` line. The queue job and the slot client call one repeat function, and each call is repeated at most once.
- **Why.** SPEC v5.5 §1 says the gate repeats once on exit 5. Item 3 put that repeat in the queue job alone, but a
  held call never becomes a queue job, so a `zone-tool test` inside a job got no repeat at all. Keeping the repeat
  inside the build queue, at the one other place a prove runs, keeps "a caller does not repeat it again" true. One
  shared function keeps the two paths from drifting.

## Amendment 2 (2026-12-25): Jin 2's exit 4 is not requeued, and every gated prove gets the one repeat

- **Who decided:** the designer, on Coord-buildq #55523, taking both of buildq's picks.
- **What changed (build-queue.md, the exit 4 and exit 5 paragraphs).**
  - A Jin 2 prove job that exits 4 is never requeued. It settles `broken` at once with its exit and a reason, and
    writes one §28 fault line for creator. The wait for Ting's index on exit 4 now applies to Jin 1 jobs only.
  - An admitted slot prove that the slot client runs through `run_tool` gets the same single exit 5 repeat as a held
    call, through the same function. So every gated `ccjin prove` is repeated exactly once.
- **Why.**
  - SPEC v5.5 §1 principle 8 says Jin 2's exit 4 "goes to creator and does not pass". The requeue cap
    (`JIN_REQUEUES = 3`, runner/constants.py:18) dates from Jin 1, where exit 4 meant Ting was not ready. Under Jin 2,
    running the job three more times changes nothing about a setup fault. It only delays the report to the one
    seat that can fix it.
  - Amendment 1 covered the held call alone. The admitted call is the other place a prove runs with no queue job.
    Leaving it out would mean a gated prove's repeat depends on how it was admitted, which no reader of §1 would
    expect.
- **Follow-up.** Buildq fixes the exit 4 requeue under tkmsnrvz#83, which then stands as a real finding.

## Amendment 3 (2026-12-25): slot jobs on a Jin 2 team too

- **Who decided:** the designer, on Coord-buildq #55829, taking buildq's pick.
- **What changed (zone/docs/build-queue.md).** Amendment 2's rule that a Jin 2 prove that exits 4 is never requeued
  covers every prove on a `jin = 2` team, a `codeteam-slot` job included. The slot client skips its exit-4 retry and
  its Ting wait there, and the call ends with exit 4 and the creator reason, with or without `--json`. The lanes line
  that a prove that exited 4 comes back with `front` now names Jin 1 only.
- **Why.** Amendment 2 already said why: SPEC v5.5 §1 gives Jin 2's exit 4 to creator, and a retry cannot fix
  Jin's setup. The text named "a Jin 2 prove job" without saying a slot job is one. So `slot/run_slot_job.py:38`
  still sent a slot prove that exits 4 without `--json` to the Ting-wait retry, and the lanes line still promised
  `front` for any prove. The Ting retry stays because a Jin 1 exit 4 does mean Ting was not ready.
- **Option not taken.** Keeping the slot retry on Jin 2. It holds a lane for up to `CODETEAM_BUILDQ_TING_WAIT` on an
  answer that will not change, and creator learns of it only after the wait.
