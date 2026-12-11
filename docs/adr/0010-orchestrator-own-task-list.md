# 0010: The orchestrator keeps its own task list

- **Date:** 2026-11-29
- **Who decided:** Bob, through creator (#20954, general.log 2026-11-28 23:07): a setup fix, required.
  Written by Designer-CodeteamJJ (Orc #21012).
- **What changed in the spec:**
  - SPEC-deck-milestones, Source: the milestone list `<product>-milestones` is the designers' list; the orchestrator
    keeps its own, `<product>-orc`, which the deck does not read.
  - SPEC-v2-idle §4 point 10: in clear mode, with `status_lists` on, the orchestrator launches with `<product>-orc`,
    the designer with the milestone list.
- **Why:** with `status_lists` on, the orchestrator and the designer shared `codeteam-jj-milestones`, so each deleted
  the other's tasks. Bob asked for `<product>-orc` to be the orchestrator's default in `task_list_env.py`, so that no
  new team starts with a shared list.
