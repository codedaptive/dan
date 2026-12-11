# 0014: Two time limits Bob keeps

- **Date:** 2026-11-29
- **Who decided:** Bob, answering land's no-timeouts questions through creator #21345 (general.log 2026-11-29
  14:13). Orc-Codeteam-jj asked for this record (#21360). Written by Designer-CodeteamJJ.
- **What changed in the spec:** `docs/design/SPEC-time-limits-2026-11-28.md`.
  - Section 1 item 3: the four land tests whose deadline is their named failure message keep their deadline
    (`test_land_local_check_no_machine_lock.py:87`, `test_land_v55_slow_publish.py:66`, `test_land_v55_slow_zit.py:71`,
    `land-team-skills-tracked.py:28,48`).
  - Section 2 item 2: the landing tool's 30 s wait for a team loop's run lock before restarting that loop after a
    publish (`wait_loop_exit`) stays. When it runs out, the restart is skipped.
- **Why:**
  - The tests: land's no-timeouts lead removed six test deadlines and recommended keeping these four, because each
    deadline is how the test reports its failure. The change reviewer and Kong's check agreed.
  - The wait: when it runs out, the restart is skipped, so section 3 item 2 (a wait that ends only the waiting) does
    not cover it, as Kong pointed out. Without it, one stuck loop would hold up every other team's restart after a
    publish.
- **What it replaces:** section 1 item 3's rule as first written, under which no test kept a deadline, and the
  reading that the 30 s wait was removed with the other local limits.
