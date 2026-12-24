# 0198: The build-output clean spec agrees with "Clean before new work"

- **Status:** accepted. It changes no behaviour that SPEC v5.5 §29 does not already order.
- **Date:** 2026-12-23
- **Who decided:** the designer, at creator's request (#45472, on Dan 2.x's finding). This follows Bob's order of
  2026-12-23 (creator #43321), which SPEC v5.5 §29 records (ADR 0182).

## What changed in the spec

`docs/design/SPEC-build-output-clean-2026-11-28.md`:
- **The head** says that SPEC v5.5 §29 is Bob's later order and governs anything this file does not say.
- **§1, who cleans.** Dan's tools clean at three points:
  - the landing tool, on join, landing and retirement (§29 step 2);
  - the landing tool, after each zone integration test run and each combined integration test run (§29 step 5);
  - the queue runner's idle clean.

  A seat never cleans for disk's sake, except when §29's gate refuses it. Then it runs the command printed in the
  refusal, or writes a kept-on-purpose line.
- **§2.1.** A publish still cleans nothing. The claim that a zone's next build starts warm is gone, because §29 step 5
  now cleans zone folders after their tests.
- **§2.2.** The idle clean is no longer "the only clean of a zone folder". It catches what the other cleans missed.
- **§3** gains step 3: a joined, landed or retired request folder is cleaned and removed at that step. One still on disk
  holds the gate.

## Why

Dan 2.x found that the two texts disagreed on owner and timing:
- **The old §1.1** said only the landing tool cleans, and no seat ever runs a clean target. But §29 step 3's refusal
  names a clean command for the refused seat to run.
- **The old §2.2** made the idle clean the only clean of a zone folder. But §29 step 5 cleans a zone folder after each
  zone integration test run and each combined integration test run.

Bob's order of 2026-12-23 is the later one, so the older file now says what §29 says. Nothing in §29 changes.
