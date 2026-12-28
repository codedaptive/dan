# A build job's record keeps how it ended (2026-11-30)

**Source.** Bob, approved, not marked required, through creator #21344 item D (2026-11-29 14:11): "Record a build
job's real exit or killing signal, never 'exit None'." Also creator #21257 item 7: `zone-tool job wait` printed
`FAIL (exit None, record None)` for jobs that ended clean.

The build queue itself is Bob's `SPEC-build-queue-2026-11-03.md` (team codeteam's designer's specs folder), and its
working description is `zone/docs/build-queue.md`. That spec gives `job wait`'s exit codes but says nothing about the
exit a job file records. This file adds that, and how a run job on a ccjin team settles (section 3).

## 1. What a settled job records
1. **A process that exited** records its exit code. This holds for a `done` job and for a `broken` one: a run job
   settled `broken` keeps the exit code its process returned.
2. **A process killed by a signal** records the exit as minus the signal number, with the reason
   `killed by <SIGNAME>`, for example `-9` and `killed by SIGKILL`.
3. **When nothing can know the exit,** the record says the exit is unknown, with the reason why. That happens with a
   run job the runner adopted after a restart, and with a slot client killed by SIGKILL. The record never shows an
   empty exit (`None`) for a job that has ended.
4. **`job wait` prints what the record holds,** so a job that ended clean prints its exit 0.
5. **A queued job whose submitter is gone** before the job starts settles `broken`, with the reason
   `submitter gone before start`, and never runs (Orc-Dan2x #3109). This holds for a slot job and a run job alike,
   and for a job waiting again after an exit 4 (section 2, point 6).

## 2. How a slot job knows its exit
1. **`codeteam-slot` keeps a gated build tool as its child** instead of exec'ing it, so it can collect the tool's
   exit. A call that only asks the tool for information (a version or help flag) is not gated, and it still execs.
   Two gated calls exec the tool at once too, because neither has a job file of its own to record into:
   - a call made inside a job that already holds a turn: a run job the runner started, or a build already in a slot;
   - a call whose job file could not be written.
2. **Signals.** The slot passes the signals it receives on to the tool. TERM, HUP, USR1 and USR2 go on at once. A
   terminal's INT or QUIT reaches only the slot because the tool leads its own process group; the slot passes those on
   if the tool is still running 2 s later, as the xcodebuild watch does. On Windows a console interrupt reaches only
   a process group the child leads, so the slot and the xcodebuild watch start the tool in its own group
   (`start_job(new_group=True)`) and pass an INT on as `CTRL_BREAK_EVENT` to that group (ADR 2072). The slot's and the
   xcodebuild watch's tool read their stdin from `/dev/null`: a tool in its own group that read the terminal would
   stop on SIGTTIN, and the slot has no silence watch to end it (buildq #16928, #17497).
3. **The record.** When the tool ends, the slot writes its exit, or the signal that killed it, into the job file
   under the queue lock.
4. **The caller sees the same.** The slot then ends the way the tool did: with the tool's exit code or, when a signal
   killed the tool, by the same signal. A caller sees what it saw when the slot exec'd the tool.
   - When the slot's own silence watch ends a hung xcodebuild, it sends TERM, then the platform kill signal (`dan.model.kill_signal()`: SIGKILL where the platform has
     it, else SIGTERM) to whatever is still alive
     10 seconds later (`KILL_AFTER`, buildq #17817), and the slot exits 124, as `timeout(1)` does, and says why
     on stderr. The record holds 124 (point 1.1): the job's process exited with it and was not killed.
5. **What this costs.** A SIGKILL sent to the slot alone cannot be passed on, so the tool runs on without the slot.
   A kill of the whole process tree reaches the tool too: the runner's hang backstop sends one to a hung run job,
   and so to any slot inside it. So does a kill of the process group. Only a kill aimed at the slot's own PID leaves
   the tool behind.
6. **A ccjin slot job that exits 4 runs once more** (Dan 1.x 57981b443, ported by buildq's port-1x-queue-waste,
   Orc-Dan2x #3237; ADR 2017). Exit 4 is ccjin's tool fault, such as Ting's index not being ready, which is no verdict
   on the code. Under Bob's METHOD-no-false-stops rule it takes a slower path, never a stop.
   - The job does not settle. It goes back to `queued`, at the front, marked to wait for Ting's index. While it waits
     it holds no slot, and the runner starts no job that is marked so.
   - Once Ting answers, the mark clears and the job waits for its turn. It then runs again and settles once, with the
     second run's exit, as point 3 records it.
   - It runs again only once. If the queue fails while the job waits, a lock stall included, the job settles `done`
     with exit 4, and the client ends with exit 4.
   - A waiter joined to the job takes the job's final exit.

   A slot job's second exit 4 is recorded as its final exit. A Jin run job's first exit 4 is also retried as described in section 3.

## 3. A run job on a ccjin team
**Source.** Creator #23470 (2026-12-02, required, a throughput fast pass). On a ccjin team, run jobs that ccjin had
proven were settled `broken` ("process gone without a fresh record"), and lanes read that as a failed G1 and
stopped. Buildq builds items 1 to 3 and 5 (`ccjin-run-settles`, buildq #23480). Zonetool builds item 4's exits
(`zone-tool-ccjin-exits`, Orc-Codeteam-jj #23662), and land builds its reading of the no-check code.

1. **Which jobs.** A run job whose manifest, the `CODETEAM_MANIFEST` in the job's own submitted `env`, has `jin.toml`
   in its `[land] root_files`.
2. **There is no record file.** zone-tool's ccjin run writes none: ccjin's receipts are the record, and the run's
   exit carries its verdict. SPEC-build-queue's "died without a record" therefore means, for such a job, that it
   ended with no verdict.
3. **How the runner settles it,** from its exit alone:
   - exit 0: `done`, result PASS;
   - exit 1: `done`, result FAIL;
   - any other exit, a signal, or an adopted job whose exit is unknown: `broken`, except for the first exit 4 retry below.

   A first exit 4 from a job not stopped by the hang backstop requeues it at the front. The runner clears its submitter, guarantee and exit-5 repeat marker; a further exit 4 settles it `broken`. Clearing the repeat marker gives the retried run its own one exit-5 repeat.

   The record keeps the exit and the reason as section 1 says. One rule comes before the exit, for every run job,
   ccjin or not: a job the runner's hang backstop stopped is `broken` with its `hung:` reason, whatever its exit
   (SPEC-build-queue, Restart). A run stopped while hung gave no verdict.
4. **What zone-tool's ccjin run exits** (zonetool #23678, Orc-Codeteam-jj #23679). The runner reads nothing but the
   exit, so the exit says exactly what ccjin found:
   - **0** only when every check the run selected is proven.
   - **1** only when at least one selected check failed. This includes a run where one check failed and another was
     neither proven nor failed (no tests, hung, broke, disputed, unproven, flaky or not available): the failure is a
     fact, and it stops the lane as any FAIL does.
   - **Exit 8, a code of its own for "no check to run",** when the run selects no check at its level. That is when
     the lane lists no check id at that level, or when ccjin's status for the run's selection answers with an empty
     checks list and no problems. It is the same test SPEC-tatertot-stage5 §2 gives G4 for a zone with no zone check.
     It is 8 because zone-tool already gives 2 to 7 other meanings (4 is WAITING). The code is neither PASS nor FAIL:
     - the runner settles it `broken` (item 3), as it settles any exit other than 0 and 1;
     - a caller that reads zone-tool's exit itself, such as the landing tool's zone-test steps, decides by the zone
       the step tests. When that zone holds no integration test file (SPEC-tatertot-stage5 §2, G4, "Holds an
       integration test file"), it records the step as skipped: a skipped step proves nothing and holds nothing
       back. When the zone holds one, exit 8 fails the step, since the zone's tests ran under no check. Bob's rule of
       12-01, "a crate or folder with no tests in the group being run is SKIPPED, not FAIL (it has nothing to run
       there)" (creator #22517), gives a step that selects no check a skip only in a zone with no integration test
       file: on 12-07 Bob ruled, through creator #25410 (2), that a zone test that selects no checks for a zone that
       has tests "must fail. Only a zone with no tests at all may pass with none." On 12-08 he narrowed it to the
       integration group (creator #26260): a zone that holds only unit or validation tests is skipped.
     - exit 8 is not the only way a G4 selects nothing. On a team without ccjin, a G4 that builds no zone-test step,
       or whose every step's test record says `NO TESTS`, is decided by the same test: it passes only when the zone
       holds no integration test file, and fails when it holds one (SPEC v5.5 §6 step 2).
   - **The same 8 through the queue.** The landing tool's zone-test steps submit their run and wait for it in one
     call, `zone-tool job submit --wait`. On a ccjin team, that call ends with 8 for a job the runner settled
     `broken` because the run exited 8, just as the run does when it runs in place. Any other broken job still gives
     3. `zone-tool job wait` keeps the exits SPEC-build-queue gives it, so it gives 3 for that job, and the record it
     prints shows exit 8 (section 1, point 4).
   - **The SKIPPED line, for a caller behind make** (zonetool #24683, Orc-Codeteam-jj #25159). The landing tool runs
     its zone-test steps through `make zone-test-one`, and make turns zone-tool's 8 into its own exit 2 (it reports
     `Error 8`). So on a ccjin team, when `zone-tool job submit` exits 8, the last line it prints, on stdout and on a
     line of its own, is exactly:

     `zone-test: SKIPPED (no check at this level)`

     - **Only then.** No other exit prints it, and neither does an exit 8 on a team that is not ccjin.
     - **A contract.** The landing tool matches this text, so it is never reworded.
     - **The last verdict wins.** The landing tool reads a step as one that ran no check when its command exits 8,
       or when it exits non-zero and the last `zone-test:` verdict line in its output is this one, coming after any
       `zone-test: BROKEN (exit 8)` printed before it. It then records the step as skipped or failed by the zone,
       as the exit 8 bullet above says. SKIPPED is printed only as the outer verdict, when no check ran, so no
       nested FAIL can come before it.
     - **Exit 0 stays PASS**, whatever SKIPPED lines its output holds.
   - **Another code for every other end.** That covers a run where no check failed but one was neither proven nor
     failed, ccjin's `no tests` (4, which a slot job first runs once more: section 2, point 6), a ccjin error, a status answer that lists problems or has no checks list, and an error in
     zone-tool itself. None of these exits 0, 1 or the no-check code, so the runner settles each `broken`.
5. **Every other run job** keeps the fresh-record rule: a job whose process is gone without a record newer than
   `record_mtime` is `broken`, whatever its exit. SPEC-build-queue (Restart) gives it two exceptions:
   - a job the hang backstop stopped is `broken` with its `hung:` reason, even when a record exists (item 3);
   - a job `zone-test` answered from an existing record instead of running (`--cached` or `--single`, as its log
     says) is `done` with that record's PASS or FAIL, flagged `answered`, with no history line, since nothing ran.

## 4. Done when
Buildq's tests show:
- that a run job and a slot job each record their real exit code, including 0;
- that a job killed by a signal records minus the signal number and `killed by <SIGNAME>`;
- that a broken run job keeps its exit code;
- that an adopted run job's record says the exit is unknown, with its reason;
- that `job wait` prints exit 0 for a clean job;
- that a run job on a ccjin team, with no record file, settles `done` PASS on exit 0 and `done` FAIL on exit 1, and
  `broken` on any other exit, a signal or adoption;
- that a run job whose manifest has no `jin.toml` among its `root_files`, or that has no manifest, still settles
  `broken` without a fresh record.

Zonetool's tests show that zone-tool's ccjin run exits:
- 0 when every selected check is proven;
- 1 when a check failed, including a run where one check failed and another was neither proven nor failed;
- 8 when the lane lists no id at the run's level, and when the status answers an empty checks list with no problems;
- a code other than 0, 1 and 8 for `no tests`, a ccjin error, a status answer with problems, and an error in
  zone-tool itself;
- that `job submit --wait` on a ccjin team ends with 8 for a job settled `broken` on exit 8, and with 3 for any other
  broken job, and that `job wait` gives 3 for both.

Zonetool's tests also show that on a ccjin team an exit 8 from `job submit` ends its output with exactly the SKIPPED
line (item 4), through `make zone-test-one` too, and that no other exit prints it.

Land's tests show that its zone-test steps read exit 8 as a step that ran no check, and so read a step that exits
non-zero through make (its 2) when the last `zone-test:` verdict line in its output is the SKIPPED line. They record
such a step as skipped, neither a pass nor a failure, for a zone that holds no integration test file, and as a
failure for a zone that holds one. Land's tests also show that G4 fails a zone with no zone check that holds an
integration test file, naming the zone and that file, passes with `no zone tests` a zone that has neither, and passes
a zone with no zone check that holds only unit or validation test files (SPEC-tatertot-stage5 §2, G4). They show too
that the orc zone's G4 runs the ids in the manifest's `orchestrator_jin_checks.zone`, and that an orc zone that holds
an integration test file and lists none there fails like any other zone. On a team without ccjin, they show that G4
fails a zone that holds an integration test file when it builds no zone-test step, and when every step's record says
`NO TESTS`, and that it passes with `no zone integration tests` a zone that holds none in either case.
