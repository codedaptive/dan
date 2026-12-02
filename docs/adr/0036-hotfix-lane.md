# 0036: The hotfix lane

- **Date:** 2026-12-01
- **Who decided:** Bob, 2026-12-01, through creator #22623 (A), marked required. Written into the spec by
  Designer-CodeteamJJ.
- **What changed in the spec:**
  - SPEC v5.5 has a new §22, "The hotfix lane". `codeteam-land <manifest> hotfix <commit>` may be run by creator or
    the team's orchestrator.
    - It skips the queue, the batch and every review before landing.
    - It runs only the hotfix's compile and the tests of the files it changes, then publishes as G8 does.
    - It then moves every zone and every open request folder onto the new base, and tells each lead whose files the
      hotfix changed or whose folder now conflicts.
    - Kong, or §21's checks, review it after it publishes, and every finding is fix-forward.
    - On a team with a Backporter, it goes straight to the Backporter for release.
  - §8's opening says a hotfix is not a landing. §9 steps 3 and 4 point to §22 step 5, where a hotfix moves open
    request folders. A paragraph under §12's table says a hotfix passes none of G1 to G7.
- **Why:** a fix that cannot wait had no road but the queue. Bob's example: moot is a week into a feature build when a
  security fix is found. The fix has to ship and be released without waiting for the feature. Until now creator's
  hotfixes went live by hand and rode the next publish (96fb0ae1 and ab671854, 12-01).
- **The designer's calls, where #22623 is silent:**
  - A hotfix made on an older base is rebased onto the base first; a conflict refuses it.
  - Its checks run in a folder of its own, and the compile is the one G7 runs for the changed packages. Tests are
    picked as G1 picks them.
  - The publish takes the landing lock only for the move. A landing whose G7 is running when the hotfix publishes
    lands again at its G8, which the spec already says for a base that moved.
  - A zone running ZITs still moves when they finish. A zone whose own commits would conflict still stays put (§9
    step 3, creator #22242), and its folders stay with it.
  - A lead is a subagent and gets no mail. So its notice is left in its folder and shown at its next tool call there,
    and its coordinator gets the same line.
  - Moving a folder under its lead must lose no edit and make no divergent change, proven by a real-jj test. The same
    move split a change into a divergent one in mortar (S-26), which is why §9 step 4 forbade it until now.
- **What it replaces:** for a hotfix only, §9 step 3's wait for open request folders and §9 step 4's rule that a
  request folder is never moved under its lead.

## Later the same day

Orc-Codeteam-jj (#22636) asked the spec to settle six points before it cuts the orders. The designer wrote them into
§22:
- **Step 1, the caller:** the tool knows it by `CODETEAM_SESSION`, as other landing commands record who ran them.
  `orc` is the orchestrator and `creator` is creator. It is a guard against a wrong caller, not a security boundary.
- **Step 2, squashes that are out:** the hotfix rebases and approves nothing itself.
  - Stage 6's moves treat a squash that is out as after any publish. Its approval holds on an empty interdiff (§7
    step 4) and is made again otherwise.
  - A squash in a running landing lands again from G6 with that landing.
- **Step 3, the checks:** the compile is the team's own G7 compile and check steps, for the zones the hotfix changes.
  The hotfix never merges onto integration. A failed compile, a failed test or a conflict onto the base refuses it,
  and no folder moves.
- **Step 5, the notice:** it names its case: dependant, conflict, or held back.
- **Step 7, the Backporter:** the Backporter is the assistant whose manifest role is `backporter`. It gets one REQUEST,
  and the tool does not wait for the release.
