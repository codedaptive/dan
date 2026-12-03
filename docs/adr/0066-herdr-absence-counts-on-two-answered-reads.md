# 0066: A seat absent from herdr counts only on two answered reads

- **Date:** 2026-12-03
- **Who decided:** Kong found the gap (#24293). Orc-Codeteam-jj picked the guard (#24294, NOTE to runtime #24241's
  order) and set its reads at 60 seconds apart for runtime (#24417's answer). The designer agreed.
- **What changed in the spec:** SPEC-api-retry-wait §4.4's "ended" record. The seat's pane closed, or the seat absent
  from herdr, now counts only when two reads at least 60 seconds apart both show it. Each must be a read where herdr
  answered: its server is running and it lists at least one other seat of the team. §6 gets a row for it.
- **Why:**
  - **A herdr restart looks like every seat ended.** While herdr restarts, a read finds no server or no panes, so
    every seat reads absent. The seats and their helpers are still running.
  - **That is the costly mistake.** A helper named dead gets a new helper in its folder (§4.5). A second helper beside
    a live one overwrites its working copy, which happened three times in one folder (ADR 0058).
  - **If herdr's restart did kill the panes,** the seats come back under new session ids, and "started since under
    another session id" still names their helpers dead.
- **Not chosen:**
  - **One read.** A single read cannot tell a herdr restart from a closed pane.
  - **Counting a read where herdr listed no seat of the team at all.** That is what a restart looks like.
