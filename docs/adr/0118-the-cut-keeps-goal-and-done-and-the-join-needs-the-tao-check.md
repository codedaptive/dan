# 0118: The cut keeps the goal and the done test, and the join needs a passing Tao check

- **Date:** 2026-12-10
- **Who decided:** Bob, answering decision 8 of the Dan charter gap list ("yes to both", via creator #30157). The
  designer wrote the lines.
- **What changed in the spec:**
  - SPEC v5.5 §4 step 1, "The cut writes the task down":
    - `wo-cut` takes `--goal` and `--done` and keeps them in the request's record (`land/wo/<request>.json`), beside
      the paths the record already holds.
    - A cut without either is refused before any folder is made. A cut for a request whose record already holds
      both needs neither again.
  - SPEC v5.5 §5 step 1, "The Tao check comes first":
    - The join refuses a request whose last commit has no passing `tool-check` record on its tree. Passing is
      tool-check's exit 0, so a security finding never refuses.
    - tool-check now records each run's result with its tree, clean runs included.
    - A clean move with an unchanged own diff keeps the record, as G1's do.
    - It holds for every join, a comment-only request's and the tool's own included.
  - §12, G1 row: names the check and the join's refusal.
- **Why:**
  - **The charter.** "What it does" 2 says each task is written down before work starts: its goal, how to tell it is
    done, and the folders it may change. Only the folders were kept; the goal and the done test lived in the
    orchestrator's REQUEST text alone.
  - **The check.** "What it does" 3 says the change is checked with `cctao check` in the request's folder. The
    check ran in the check slot, but nothing refused a request that never ran it (`bin/land_v55/cmd_join.py:23-34`).
  - **The record.** tool-check recorded findings only, so a clean run left no record and a gate had nothing to read.
- **The designer's calls:**
  - **Passing, not clean.** "Clean" in Bob's words is read as tool-check's pass, which includes security-only
    findings and rules that cover nothing. Rule 12 and the charter's always-true 6 say a security finding never stops
    work.
  - **A clean move keeps the record**, for the same reason G1's records stand (§5 step 2): the result goes by content.
    The charter's always-true 7 runs a check again only when its files changed or its last run failed.
  - **The tool's own join.** For a folder whose lead ended, the tool runs the check first, since there is nobody to
    run it. A folder that fails it waits for the coordinator.
  - **A resumed lead's cut** needs no new goal or done test: the record already holds them.
