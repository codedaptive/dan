# 0075: The agent check makes no fresh start after a resume that did not bring a seat's types back

- **Date:** 2026-12-03
- **Who decided:**
  - Creator's mail watch reported three seats still short after their one resume (#24680 (2), (3); codeteam #24669).
  - Orc-Codeteam-jj asked whether a fresh start should follow, and recommended one for an idle seat (#24695).
  - The designer answered no.
- **What changed in the spec:** SPEC-agent-check gets §4 item 5. A fresh start after a failed resume is not chosen.
  The check's behaviour is unchanged: one resume, then the report of §2.3.
- **Why:**
  - **Fresh starts come back short too.** ccvcslib's Coord-lib, started fresh at 04:31 on 12-03, listed the same five
    types (creator #24439). tessera's Kong, started fresh at 06:25, listed one type (creator #24680 (3)). Of the
    fresh starts on record, only jin's Coord-checks, at 00:37, came back whole (jin #24434).
  - **A fresh start costs something.** It ends the seat's conversation. It is also itself a start the check would look
    at again, so a rule for it needs a bound, for a gain these three cases do not show.
  - **The report already reaches whoever can act.** The orchestrator gets the NOTE (§2.3) and can ask for a fresh
    start of a seat that needs one, as jin did.
  - **The cause is still unknown.** A seat that keeps listing the same short set points at its start or its agent
    files, not at the check.
- **Not chosen:**
  - **A fresh start of any idle seat with nothing running after a failed resume** (Orc-Codeteam-jj's recommendation).
    For the reasons above.
