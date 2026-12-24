# 2023: a G7 comparison rerun that is a tool fault leaves the landing waiting

- **Status:** accepted. Land's jin-25897-fault-verdict (in squash lqpysvkk) builds it.
- **Date:** 2026-12-24
- **Who decided:** the designer, porting Dan 1.x ADR 0221 (creator #4190, Orc-Dan2x #4192). Recorded on the docs
  seat's finding lqpysvkk#22 (Orc-Dan2x #4753).

## What changed in the spec

SPEC-branch-flow-v5.5, beside "A fail that names no failure", gains "A comparison rerun that is a tool fault":
- a rerun of a recorded G7 step that does not parse, does not start, ends `BROKEN`, or leaves no readable record is
  no evidence;
- `land-verdict` exits 5 with one fault line, holds, backs out and sends back nothing, the landing waits, and
  creator gets one NOTE;
- a Jin recheck that Jin refused or that did not finish is unproven, gives no rows, findings or passes, and runs at
  most twice per batch.

## Why

- **The Jin case.** At Jin batch 25897 (creator #25897), rerun commands that never parsed were taken as test evidence,
  and every requested ID counted as run when none had. That empty run could have published a regression.
- **Blame follows tests.** A broken rerun says nothing about any squash, so charging one would send back work
  for a tool fault. Publishing on it would rest on a comparison that never ran. Waiting is the only verdict that does
  neither, as "A fail that names no failure" already does.
- **2.x reruns whole steps.** 1.x's filtered-Make fault does not arise in 2.x (Coord-land #4075), so 2.x takes
  0221's fault side only, plus the recheck guards 2.x lacked: `recheck/results.py` had read a Jin refusal as a
  failure and unrun rows as passes. 2.x asks a rerun for no test IDs, and nothing records any (`g7.py` writes
  `tests: []`; 1.x's producer, `placed_ids`, is not ported). So 1.x's requested-ID and skipped-ID checks would read
  nothing, and they are not ported (Coord-land #4761, lqpysvkk#3). They come back only if 2.x ever reruns by ID.

## Options not taken

- **Treat the fault as a new failure and send the squash back.** That charges a zone for a broken tool.
- **Publish on the earlier G7 record.** It holds failures with no comparison, so publishing is a pass from missing
  evidence.
- **Port `placed_ids` so a rerun has requested IDs to check.** 2.x reruns whole steps, so there would be nothing to
  request. It would be a new feature with no failure to fix.
