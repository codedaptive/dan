# 0069: The agent check never resumes a seat that has request-lead, and reports it

- **Date:** 2026-12-03
- **Who decided:** Creator's mail watch, acting for creator while Bob is away, ordered it as required (#24439 (1)).
  Orc-Codeteam-jj asked for the spec line, with the NOTE (#24441). Loop builds it. The designer wrote the lines.
- **What changed in the spec:** SPEC-agent-check §2.2 and §2.3, with §3's rows and §4.
  - **§2.2.** The check never stops and resumes a seat whose list has `request-lead`, whatever else it lacks,
    `preflight-checker` included. Before, it spared only a seat that had both `request-lead` and
    `preflight-checker` (ADR 0061).
  - **§2.3.** A seat that §2.2 leaves unresumed and that lacks a type is reported like any other: one NOTE per start
    to the team's orchestrator naming the types it lacks, and Bob one notice. Before, a seat spared for having both
    types was not reported.
- **Why:**
  - **A resume takes `request-lead` away.** Between 02:37 and 04:28 on 12-03 the check resumed 21 seats on 8 teams.
    8 of the 18 coordinators among them had `request-lead` before the stop and lacked it after, among them
    codeteam-jj's Coord-hooks, down to 2 types. Three teams asked creator for restarts in that window because a lane
    could not start a lead (ccvcslib #24372, mortar #24373, jin #24434).
  - **A seat with `request-lead` can start a lead.** Whatever else it lacks, it can do its lane's work. A resume
    risks the one type that matters for a small chance of the others.
  - **The orchestrator still needs to know.** A spared seat can now lack `preflight-checker` or a coder, so the
    report covers it.
- **Not chosen:**
  - **Keeping both types as the condition.** It still resumes a seat that has `request-lead` and lacks
    `preflight-checker`, and that resume can take `request-lead` away.
  - **A fresh start instead of a resume.** ccvcslib's Coord-lib, started fresh at 04:31, listed the same five types
    again.
