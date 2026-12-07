# 0085: zone-tool's exit 8 prints one SKIPPED line for a caller behind make

- **Date:** 2026-12-03
- **Who decided:**
  - Coord-zonetool proposed the line (#24683).
  - Land built its reading in exit8-skip-line, which rides land's squash `nkxpvwzu`. Its review found that no spec
    named the line.
  - Orc-Codeteam-jj asked for it in the spec as a contract (#25159). The designer wrote it.
- **What changed in the spec:** SPEC-build-job-exit §3 item 4 gets "The SKIPPED line, for a caller behind make".
  - On a ccjin team, an exit 8 from `zone-tool job submit` ends its output with exactly
    `zone-test: SKIPPED (no check at this level)`, and no other exit prints it.
  - The text is a contract with the landing tool.
  - The landing tool reads it as the last verdict line, and exit 0 stays PASS.
  - §4 gets zonetool's and land's tests for it.
- **Why:**
  - **make hides the 8.** The landing tool runs its zone-test steps through `make zone-test-one`, and GNU make turns
    any failing command's exit into its own 2. So the exit 8 that item 4 defines never reached the landing tool, and a
    step with no check to run read as a failure.
  - **One line, last.** A nested run can print `zone-test: BROKEN (exit 8)` before it. Taking the last verdict line is
    safe, because SKIPPED is printed only when no check ran, so no nested FAIL can come before it.
- **Not chosen:**
  - **Calling zone-tool directly instead of through make.** The make targets are every lane's one way to run tests,
    and the landing tool's steps use the same ones.
  - **A make target that passes zone-tool's exit through.** GNU make exits 2 for any failed recipe and has no way to
    pass on the recipe's own code.
