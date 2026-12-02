# 0048: What zone-tool's ccjin run exits

- **Date:** 2026-12-02
- **Who decided:** Orc-Codeteam-jj #23679, on zonetool #23678 (order `zone-tool-ccjin-exits`, #23662). The no-check
  rule follows Bob's empty-group rule (creator #22517, 2026-12-01). Written into the spec by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-build-job-exit §3 gains item 4, "What zone-tool's ccjin run exits". The old
  item 4 is now 5, and §4 "Done when" gains zonetool's and land's rows. zone-tool exits:
  - 0 only when every selected check is proven;
  - 1 only when a check failed, which includes a run where one check failed and another was neither proven nor
    failed;
  - a code of its own when the run selects no check at its level. The runner settles that code `broken`, and the
    landing tool's zone-test steps record that step as skipped;
  - another code for every other end, which the runner settles `broken`.
- **Why:**
  - The runner settles a ccjin run job from its exit alone (ADR 0045), so the exit has to be exact. zone-tool
    exited 0 for a run with no check at its level, which settles `done` PASS for a run that proved nothing. It also
    exited 1 for ccjin errors, ccjin's `no tests` and its own crashes, which settles FAIL when no check failed
    (Orc-Codeteam-jj #23662, sev 1).
  - A mixed run exits 1 because a failed check is a fact, and the lane stops on it as on any FAIL.
  - "No check to run" is neither a pass nor a failure. Bob: "a crate or folder with no tests in the group being run
    is SKIPPED, not FAIL (it has nothing to run there)". Its own code lets the landing tool tell it apart from a
    failure and from a run that broke. G4's `no zone tests` (SPEC-tatertot-stage5 §2) uses the same test.
- **Not chosen:**
  - Exit 2, broken, for "no check to run", as zonetool first built it. The landing tool's zone-test steps would then
    fail a step that had nothing to run, against Bob's rule.
  - A fourth result in the build queue, "skipped". The queue's results are Bob's SPEC-build-queue, which belongs to
    team codeteam, and `broken` with the exit kept in the record already tells a reader what happened.
  - A number fixed in the spec. Zonetool picks it so it does not clash with zone-tool's other exits, and names it in
    its INTERFACE.
