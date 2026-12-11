"""The exits of zone-tool's ccjin run that are neither PASS (0) nor FAIL (1) (SPEC-build-job-exit §3 item 4).

The runner settles both `broken`, as it settles any exit but 0 and 1. NO_CHECKS is not 4, ccjin's own "a check ran
no test", because zone-tool already exits 4 for a job still WAITING (job wait, job submit --wait, run_fallback), and
not 3, 5, 6 or 7, which zone-tool's job and test commands already give (6: test-one's exit for a planned file leg that
ran no test)."""

# The run selects no check at its level: the lane lists no id there, or ccjin's status answers an empty checks list
# with no problems. A caller reading zone-tool's exit (the landing tool's step_outcome) records the step skipped;
# zone-tool job submit prints `zone-test: SKIPPED (no check at this level)` (skipped_line) for make's callers, which
# see make's exit 2.
NO_CHECKS = 8
# Every other end with no verdict: ccjin's no tests, an error answer, a status with problems or no checks list, a
# check neither proven nor failed, and an error in zone-tool itself.
NO_VERDICT = 2
