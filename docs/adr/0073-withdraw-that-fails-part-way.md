# 0073: A withdraw that fails part way

- **Date:** 2026-12-03
- **Who decided:** Land picked both cases (#24575), building ADR 0068's follow-up. Orc-Codeteam-jj confirmed them
  (#24577). The designer wrote the line (#24579).
- **What changed in the spec:** SPEC-branch-flow-v5.5 §7 step 6 gains a bullet.
  - **The change ID is retired, then a later jj step fails.** The squash is withdrawn. The withdraw keeps its
    withdrawn record, closes the review, carries its `--fixes` and tells Kong and Nagatha as an exit-0 withdraw does,
    then exits 1.
  - **The withdraw cannot read whether the squash is still out.** Nothing is withdrawn. Its record, the review and
    the approval stay, and it exits 1. G8 holds the squash back through the record (§8 step 4), and the orchestrator
    settles it. "Its approval ends" applies only to a withdraw that happened.
- **Why:**
  - **A retired change ID is the withdraw.** The zone's next squash is a new change from then on, so Kong and
    Nagatha need the same notice as for any withdraw, or Nagatha could wait for a squash that will never come.
    Exit 1 tells the zone that a step failed.
  - **An unknown state withdraws nothing.** Dropping the approval for a squash that may still be out would act on a
    guess. The record keeps G8 from publishing it until the orchestrator settles it.
- **Not chosen:**
  - **Dropping the approval whenever a withdraw fails.** It would drop the approval of a squash that may never have
    been withdrawn.
