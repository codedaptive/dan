# 0052: The loop resumes a session whose turn ended on an API error

- **Date:** 2026-12-02
- **Who decided:** Bob's order of 2026-11-19 covers this case: "a session whose last turn ended on an API error gets
  the resume line once any model call on the machine succeeds". Creator #23790 (2026-12-02, the mail watch acting
  for creator while Bob is away) confirmed that #23780 had not taken this case out of the order, and gave it to the
  designer for the same spec and build. Designer-CodeteamJJ wrote the details.
- **What changed in the spec:** SPEC-api-retry-wait-2026-12-02 has a new section 3, "A turn that ended on an API
  error". The sections after it moved down by one.
  - The check for such a turn runs when a working session's turn ends. It no longer sits in the pane-close block.
  - A stall is reported once, as before.
  - Once a seat of the same family has finished a turn after the stall began, the loop types a resume line, with no
    Esc.
  - The line is typed once per stall. If the resumed turn also ends on an API error, the orchestrator is told the
    resume did not take.
- **Why:**
  - ADR 0051 left this case out as kept for Bob's review. Creator #23790 showed it is already Bob's order, so it is
    built now, in the same build.
  - **The same proof as the retry wait.** A turn of the same family, finished after the stall began, shows that a
    call made after the fault has been answered.
  - **No Esc.** The turn has ended, so there is nothing to interrupt, and an Esc at an idle prompt can open the
    rewind menu.
  - **Once per stall.** Some errors come from the session's own call, such as a request too large. Those would come
    back after every resume line, and each turn another seat finished would set off the next one.
- **Not chosen:**
  - **A wait of 5 minutes before the line.** In the retry wait, that time comes from the line standing on the
    screen. An ended turn has already stopped, and the proof is enough.
  - **Resuming again after a failed resume.** Mail still reaches the session, and the orchestrator is told.
