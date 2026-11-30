# 0017: A build job's record keeps its exit or killing signal

- **Date:** 2026-11-30
- **Who decided:** Bob, through creator #21344 item D (2026-11-29 14:11), approved and not marked required.
  Coord-buildq asked how to record it (#21610), with three picks. Designer-CodeteamJJ wrote them into the spec as
  asked.
- **What changed in the spec:** a new file, `docs/design/SPEC-build-job-exit-2026-11-30.md`.
  - A settled job records its exit code. A signal is recorded as minus the signal number, with `killed by <SIGNAME>`.
    Where no exit can be known, the record says so, with the reason. The record never shows `None`.
  - `codeteam-slot` keeps a gated build tool as its child and passes signals on to it. It writes the exit into the job
    file, then ends the way the tool did.
- **Why:**
  - `zone-tool job wait` printed `FAIL (exit None, record None)` for jobs that ended clean (creator #21257 item 7).
  - A slot job settled with no exit because `codeteam-slot` exec'd the tool, so nothing could collect its exit
    (`bin/buildq/runner/runner_reconcile.py:94-95`).
  - A broken run job dropped the exit code its process returned (`runner_reconcile.py:82`, `:88`).
- **Cost accepted:** a SIGKILL aimed at the slot's own PID leaves the tool running without it. A tree kill (as the
  runner's hang backstop sends to a hung run job) and a process-group kill still reach the tool.
- **Not chosen:** reading the exit of a non-child process from the runner. macOS gives a process's exit status only to
  its parent.
- **Later the same day** (Coord-buildq #21749, from the build): §2.2 now names the signals. TERM, HUP, USR1 and USR2
  are passed on at once. INT and QUIT are passed on only if the tool still runs 2 s later, because a terminal sends
  them to the tool directly through the process group; that is the xcodebuild watch's rule
  (`bin/buildq/slot/watch_build.py`). §2.4 now says a hung xcodebuild that the slot's silence watch ends records
  exit 124. The job's process, the slot, exited 124 as `timeout(1)` does, so point 1.1 applies, not 1.2's signal form.
- **Also later** (Kong #21795, Orc-Codeteam-jj #21797): §2.1 now names the two gated calls that still exec the tool:
  one inside a job that already holds a turn, and one whose job file could not be written. Neither has a job file of
  its own, so there is no record to write. The hold log's retention, which rode the same build, got no spec line: it is
  the build queue's own working detail, ordered by Orc-Codeteam-jj (#21611) and described in `zone/docs/build-queue.md`,
  and this spec covers only the exit a job file records.
- **What it replaces:** nothing in the spec. Before this, the records left the exit empty.
