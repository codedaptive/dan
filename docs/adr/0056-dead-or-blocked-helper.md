# 0056: A quiet helper is dead only when it is gone; a blocked one is named with what it waits on

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ wrote it, on Orc-Codeteam-jj #23913 (2) and #23926.
  - Both came from creator #23909 (d) and #23925 (the mail watch, acting for creator while Bob is away; required).
  - Those in turn came from moot #23886 and Orc-Moot #23924.
  - Orc's #23926 drew the line between dead and blocked, and this ADR puts it in terms of the records.
- **What changed in the spec:** SPEC-api-retry-wait-2026-12-02:
  - §4 gains points 4 to 6:
    - **Point 4** sorts a quiet helper into four states: handed back, hung, blocked or dead.
      - **Dead:** it has not handed back, and either Claude Code has closed it (`"finished": true` in its
        `.meta.json`), or it has sat in no waiting state for 5 minutes.
      - **Blocked:** its transcript ends on a tool call with no result, or on a turn it ended while something it
        started still runs. It is named with what it waits on, including a build-queue job's ticket.
    - **Point 5:** the loop tells the session of a dead helper in one NOTE within 5 minutes. The session starts a new
      helper in the same folder.
    - **Point 6:** the patrol's `DEAD LEAD` and `watch-agent`'s exit 3 take the same rule. A blocked lead gets a
      `BLOCKED LEAD` line, and `watch-agent` keeps waiting on it with exit 4.
  - §6 (Done when) and §7 (Not chosen) gain the matching rows. A source paragraph names the case.
- **Why:**
  - **Quiet was taken for dead.**
    - The patrol called a lead dead when its folder was untouched for 60 minutes with nothing running in it.
      `watch-agent` called it stalled after 12 minutes with no transcript write and no build process.
    - A lead waiting on a build-queue job fits both, because the job runs outside its folder.
    - On 12-02 moot started a new lead in a folder that still had a live one, three in one folder.
    - `watch-agent`'s own notes call that false call the expensive one.
  - **The records tell the states apart.**
    - A tool call with no result is a call still running.
    - An unanswered `api-request` is a wait on the API, which §4 point 2 already covers.
    - A helper handed back when its transcript holds `SubagentHandback` (Claude Code 2.1.307 and later) or a last
      answer with nothing it started still running.
    - Claude Code marks a closed helper `"finished": true`.
    - A helper in none of these states that writes nothing has stopped. Claude Code writes the next `api-request` as
      soon as a tool's result is in.
  - **Five minutes, not the patrol's 60.** Creator asked that the session hear of a dead lead in minutes. The
    sorting above keeps the short wait from calling a waiting lead dead.
  - **Naming the wait** is what the session needs to act on a blocked lead. Moot's lead that waited 10.8 hours was
    blocked on a test job that never returned. That job is zonetool's fault to fix; with the wait named, a session can
    see it.
- **Not chosen:**
  - **Quiet time, or an empty folder, as proof of death.** That is the fault itself.
  - **A limit on how long a helper may stay blocked.** What it waits on has its own limits, such as the build
    runner's hang backstop.
  - **The loop starting the new helper itself.** As in §4 point 3, Bob's order of 11-19 gives restarting to the
    parent, which knows the work.
