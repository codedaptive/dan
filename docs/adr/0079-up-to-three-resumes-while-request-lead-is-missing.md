# 0079: The agent check resumes a seat up to three times while request-lead is missing

- **Date:** 2026-12-03
- **Who decided:**
  - Creator's mail watch, acting for creator while Bob is away, gave the numbers and offered this to Orc-Codeteam-jj
    and the designer to decide, as a fast pass: "draw again, up to a small fixed number" (#25036). It did not order it.
  - Orc-Codeteam-jj recommended three resumes (#25037).
  - The designer agreed and wrote the lines. Loop builds it.
- **What changed in the spec:** SPEC-agent-check: a new opening paragraph on the cause, §1.3, §2.3, §3 and §4.
  - **The cause** goes in where the spec said it was not known.
  - **§1.3.** A seat whose agent file allows `request-lead` and whose list lacks it is resumed again after each resume
    that leaves it lacking `request-lead`, up to three resumes for one start. It stops once its list has
    `request-lead` (§2.2). A seat whose agent file does not allow `request-lead` keeps one resume. Each resume takes
    its turn in the machine's one-at-a-time record.
  - **§2.3.** The report comes after the last resume, once per start.
  - **§4.** Item 5 now says a fresh start is the same draw as a resume. Items 6 and 7 are new: no limit, and further
    resumes for other types.
- **Why:**
  - **The cause is known now** (loop #24953, Orc-Codeteam-jj #24954). Claude Code 2.1.328 reads `.claude/agents` under
    a 3-second limit and silently keeps what it has read. `request-lead` is the tenth file in the order the folder
    lists. So each start or resume is a new draw with the same odds, and a seat's short list says nothing about its
    next draw.
  - **The numbers.** After moot's 13:35 publish on 12-03, at load 165 to 220, 17 of 34 fresh coordinator starts lacked
    `request-lead`. 9 of those 17 still lacked it after one resume, and could not start a lead (creator #25036). At
    about one in two per draw, three resumes leave about one in eight.
  - **A resume costs little.** It keeps the conversation. ADR 0075 turned down a fresh start, which ends it.
- **What ADR 0075 still holds:** no fresh start. It reasoned that the cause was unknown. Now that the cause is known,
  a fresh start is the same draw as a resume at a higher cost, so the check's further draws are resumes.
- **Not chosen:**
  - **No limit, or more than three.** Each resume holds the machine's one turn for up to a minute, and a load that cuts
    most reads short would stop the same seat again and again while the others wait.
  - **More resumes for another missing type.** Only `request-lead` stops a coordinator's work, and a resume can take
    it away (ADR 0069).
  - **Waiting for the agent files to be copied instead of linked** (loop #24953). That is the catalog's change, and
    creator holds it (Orc-Codeteam-jj #24954). Loop's count supports it: in a scratch folder, 14 starts each, up to 12
    at once, copies listed every type in 14 of 14 starts and links in 10 of 14 (Orc-Codeteam-jj #25054,
    `workcrews/loop/ledger/reports/agent-count-study.md`). Orc-Codeteam-jj asked that the three resumes be weighed as
    a stopgap until it lands. They were kept: the change has not landed, nine seats could not start a lead meanwhile,
    and a further resume runs only for a seat still short of `request-lead`, so it costs nothing once the copies stop
    the short lists.
