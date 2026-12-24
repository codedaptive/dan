# 2017: a ccjin slot job that exits 4 waits for Ting and runs once more, and a gone submitter's job is broken

- **Status:** accepted. It is built: buildq's port-1x-queue-waste ports Dan 1.x 57981b443, which live 1.x already
  runs.
- **Date:** 2026-12-23
- **Who decided:**
  - The designer, on Orc-Dan2x's decision request (#3237, MOOT fact "decision needed dan-2x
    buildq-exit4-requeue"), taking the pick of buildq, Kong and the lead. Under Bob's METHOD-no-false-stops rule.
  - The submitter rule is Orc-Dan2x's choice #3109.

## What changed in the spec
- **SPEC-build-job-exit §2 point 6 (new).** A ccjin slot job that exits 4 goes back to the front of the queue to wait
  for Ting's index, holding no slot. It runs once more and settles with that run's exit. If the queue fails while it
  waits, it settles `done` with exit 4.
- **§3 item 4:** exit 4 still settles `broken` for a run job, and for a slot job's second exit 4.
- **§1 point 5 (new).** A queued job whose submitter is gone before it starts settles `broken` (`submitter gone before
  start`) and never runs.

## Why
- Exit 4 is a tool fault: Ting not ready, no verdict on the code. Settling it `broken` stopped a lane for something
  that is neither a failing test nor a failing build. Waiting for Ting and running once more is the slower path Bob's
  rule asks for.
- One more run, not more, means a lasting fault still ends.
- A job whose submitter is gone has nobody to read its result, so running it is waste.

## What a user sees
- A lead's ccjin call that met an unready Ting index waits, then gives the real verdict, instead of failing with 4.
- A job left queued by a killed submitter is settled `broken` and never runs.
