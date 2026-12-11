# 0064: A helper's session has ended when the loop's records show its process gone

- **Date:** 2026-12-03
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj #24237 (answered in #24240), from runtime #24236. Orc
  picked reading the loop's own records. The designer added the seat started since under another session id.
- **What changed in the spec:** SPEC-api-retry-wait §4.4's dead records. "Ended or been replaced" is now two records.
  - **Replaced, as before.** The helper's transcript was last written before the session's current start, which is
    a startup or a resume recorded in the session's own transcript.
  - **Ended, new.** The process that ran the session is gone, read from the loop's own records: the seat's pane
    closed, the seat absent from herdr, or the seat started since under another session id.
  - §6 gets a row for it.
- **Why:**
  - **Claude Code writes no record when a session ends.** Runtime found no `SessionEnd` record in about 100,000 hook
    records. So "ended", as the spec put it, could never be read, and a session that ended without restarting left
    its helpers judged by their state forever.
  - **Its helpers cannot outlive it.** A helper runs inside its session's `claude` process (§4.4), so when that
    process is gone, so is every helper in it. Looking for a helper's own process proves nothing (ADR 0058). The
    process of the session that started it does prove something.
  - **A fresh start is the same gap.** A seat started fresh runs under a new session id and writes a new transcript.
    So the old transcript never shows a later start, and the "replaced" check misses it.
- **Not chosen:**
  - **Waiting for Claude Code to write an end record.** None exists.
  - **Calling a helper dead when its session's transcript has been quiet for a while.** Quiet proves nothing
    (ADR 0058).
