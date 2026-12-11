# 0054: The no-check exit is 8, and `job submit --wait` passes it through

- **Date:** 2026-12-02
- **Who decided:** Orc-Codeteam-jj #23867, on zonetool #23865, picked the path; Designer-CodeteamJJ wrote it into the
  spec. The number is zonetool's, from its `zone-tool-ccjin-exits` order.
- **What changed in the spec:** SPEC-build-job-exit-2026-11-30 §3 item 4 used to leave the number of the "no check to
  run" exit to zone-tool's INTERFACE. Now it says:
  - the exit is 8;
  - on a ccjin team, `zone-tool job submit --wait` ends with 8 for a job the runner settled `broken` on exit 8, as the
    run does in place, and with 3 for any other broken job;
  - `zone-tool job wait` keeps SPEC-build-queue's exits and gives 3, while the record it prints shows exit 8.
  The section's Done when names 8 and the submit path.
- **Why:**
  - **The number.** zone-tool already uses 2 to 7, with 4 for WAITING, so ccjin's own 4 ("a check ran no test") could
    not be used, and 8 is the first code free.
  - **The path.** The landing tool's zone-test steps run `zone-tool job submit --wait 0`
    (`bin/land_v55/core/landing/zone_tests.py:13`, `core/queue/repo_test_steps.py:29`), and read its exit. Passing 8
    through gives one code whether the run goes through the queue or runs in place, so land reads 8 as skipped
    either way.
- **Not chosen:**
  - **Land reading the exit only through `job wait`.** `job wait`'s exits are Bob's (SPEC-build-queue: 0 done,
    4 waiting, 3 broken), and land does not call it for these steps.
  - **8 from `job wait` too.** That would change Bob's exits for one case.
