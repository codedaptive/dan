# 0004: The v2 loop's idle exit and idle_mode get a spec

- **Date:** 2026-11-28
- **Who decided:**
  - Bob, through creator: #7469 (2026-11-20, clear mode), #17517 (2026-11-25, the manifest key and the moot guard),
    #20168 (2026-11-27, the 1 h idle exit).
  - Orc-Codeteam-jj: #20169, #20365, #20230.
  - The loop lead's choices: v2/DECISIONS.md 5547-5554, written before the 2026-11-28 freeze. 5554 is Coord-loop's
    answer to Kong #20478.
  - Written by Designer-CodeteamJJ (Orc #20599, Kong #20594).
- **What changed in the spec:** a new file, `docs/design/SPEC-v2-idle-2026-11-28.md`, with five sections:
  - idle exit: 1 h by default, `idle_exit_h` overrides it, and the lane's zone folder is cleaned;
  - team idle: a work order held with `wo-hold` is not open work;
  - `idle_mode` clear or compact, compact by default;
  - clear mode, with its command check, the moot guard, the handoff and read-back, the staff and lane finishes, the
    70% point and the task lists;
  - what was not chosen.
- **Why:**
  - No spec held these rules. Kong had no section to judge the loop's idle-exit squash against, and the only record
    was the frozen DECISIONS file.
  - The 1 h default replaces DECISIONS 48's 6 h, because moot's lanes sat done for hours holding slots and folders.
  - 48's other clauses carry over: nothing waiting, and never the orchestrator, a designer, `keep_awake` or a held
    session.
  - DECISIONS 5550 supersedes the wo-held clauses of 516 and 580.
- **Not chosen:** keeping the rules in v2/DECISIONS.md, which is frozen and never cited for what to build.
