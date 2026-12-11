# 0072: job submit's ccjin status lookup waits at most 10 seconds, and is not stopped

- **Date:** 2026-12-03
- **Who decided:** Creator's mail watch, acting for creator while Bob is away, ordered it as required (#24439 (2)).
  Zonetool built the bound (#24521, 5bde39ec). Kong asked for the spec line before it lands (Orc-Codeteam-jj #24524).
  The designer wrote the line and kept the lookup running to its end (#24526).
- **What changed in the spec:** SPEC-tatertot-stage5 §5.1's table of zone-tool rules that read ccjin gains a row.
  `job submit --cached` asks `ccjin status` whether the run's checks are proven before it queues the job. When the
  status has not answered within `CODETEAM_CCJIN_STATUS_WAIT` seconds (default 10), submit reads the checks as not
  proven and queues the job, which answers for itself. Only this lookup is bounded, and the bound ends only the
  waiting: the lookup is not stopped.
- **Why:**
  - **The lookup kept jobs off the queue.** In moot's CorpusKit folder, `ccjin status` took about 45 minutes and then
    20, and the job was not in the queue meanwhile, so `job status` showed nothing.
  - **The job answers for itself.** Its own `ccjin run` answers from a receipt when the checks are proven, so
    queueing it loses nothing.
  - **Not stopped, because of the time-limits spec.** Zonetool's 5bde39ec kills the status process group when the
    wait runs out (`zone/zone_tool/ccjin_json.py:51-52`). SPEC-time-limits §1.2 counts stopping a local command
    because time has passed as a time limit. §1.1 gives local programs none, and only Bob keeps one (ADR 0014). A
    wait that ends only the waiting is not a time limit (§3 item 2). So the kill is a fix-forward to zonetool, and its
    squash is not held for it.
- **Not chosen:**
  - **Stopping the lookup when its wait ends,** as zonetool built it. It would cancel no work, and left running the
    lookup reads the same folder again beside the job. But it is a time limit on a local command, which only Bob
    adds.
  - **Asking ccjin only for the check ids the key selects,** creator's other option. CorpusKit's lane lists no ids,
    so its status selects by path. That is moot's manifest, which is creator's to fix.
