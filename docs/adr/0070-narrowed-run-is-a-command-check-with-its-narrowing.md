# 0070: A narrowed run is one command check, with its narrowing in the command

- **Date:** 2026-12-03
- **Who decided:** Kong found the gap in zonetool's yykmnxmq (#24288; Nagatha's fix-forward yykmnxmq#1). Zonetool
  built the fix (slplqzwo, READY 04:27). The designer wrote the line, from creator #23782 on Orc-Moot #23746.
- **What changed in the spec:** SPEC-tatertot-stage5 §1, "The level a test group runs", gains a bullet. A run narrowed
  by `PYTEST_ARGS`, `SWIFT_TEST_ARGS` or `CARGO_TEST_ARGS` runs as one command check, with each narrowing it sets
  written into its command as `NAME=value`.
- **Why:**
  - **A narrowed run ran the whole check.** On moot, `make zone-test-one` with `SWIFT_TEST_ARGS` or
    `CARGO_TEST_ARGS` narrowed nothing under ccjin 0.4.0, and the whole unit check ran past 30 minutes.
  - **A narrowing kept only in the environment shares the whole run's receipt.** ccjin keys a receipt on the
    command's words. Kong's probe showed a narrowed pass answered as proven to a later whole run of the same folder,
    with nothing run. Written into the command, the two runs have different keys.
- **Not chosen:**
  - **`--fresh` whenever a narrowing is set.** It runs the narrowed tests every time, even when nothing they cover
    has changed, and still leaves a narrowed receipt that a whole run could read.
