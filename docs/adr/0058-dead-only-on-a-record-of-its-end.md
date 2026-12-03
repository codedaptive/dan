# 0058: A helper is dead only on a record of its end; the retry wait is alive

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on loop's evidence: Orc-Codeteam-jj #23941, from loop #23940. That evidence
  replaces Orc's #23938. It corrects ADR 0056, written an hour earlier for the same requests (creator #23909 (d) and
  #23925). ADR 0056 is left as written, as the record for its version of the text. Orc's squash 612ec493 published that
  version before this correction joined.
- **What changed in the spec:** SPEC-api-retry-wait-2026-12-02 §4.
  - **Point 4, dead:** a helper is dead only when one of these records shows its end:
    - Claude Code's interrupt entry, `[Request interrupted by user]`;
    - a `TaskStop` for its id in its session;
    - closed without a hand-back (`"finished": true` in its `.meta.json`);
    - its session ended or replaced since it started.
    ADR 0056's other way to be dead, 5 minutes in no waiting state, is removed.
  - **Point 4, the retry wait:** ADR 0056's "hung" state is renamed the retry wait. The last entry is an unanswered
    `api-request`, and every earlier tool call has its result. Such a helper is alive and never dead. Points 2 and 3
    still cover it.
  - **Point 4, quiet:** a helper in none of point 4's states is named quiet, with its last entry, and is never dead.
  - **Point 4, no second helper:** no new helper is started in a folder whose helper is in the retry wait, blocked or
    quiet.
  - **Point 2:** a helper last written before its session's current start is now counted dead. Before, it was "gone,
    not hung" and named nowhere.
  - **Point 5:** the dead NOTE goes to the session as it runs now. No NOTE goes for a helper the session stopped
    itself, or for one its first prompt after a restart already named (SPEC-branch-flow-v5.5 §9 step 9).
  - **Point 6:** the patrol names the retry-wait and quiet states too. `watch-agent`'s exit 4 names the state.
  - §6 and §7 follow.
- **Why:**
  - **The retry wait is silent for a helper.**
    - codeteam-jj's own lead wrote nothing for 3 hours 17 minutes after an `api-request` (21:20:29Z), then resumed by
      itself on Claude Code 2.1.328.
    - The retry line shows only on a screen, and a helper has none.
    - So no quiet time proves death. ADR 0056's 5 minutes would have called that lead dead. Its premise was that
      Claude Code writes the next `api-request` at once after a tool's result, and the retry wait breaks that premise.
    - moot's GeniusLocusKit lead was killed while in this state.
  - **No process to look for.** A helper runs inside its session's own `claude` process, so "no process left" is
    always true of it.
  - **Only records of an end prove death.** Loop's investigator found these four. The one truly dead lead of 12-02,
    jin Kong's `agent-a7f0bd236f68e33e5`, was one whose session had been replaced, which ADR 0056's text did not name
    dead.
  - **A second helper in a live one's folder overwrites its working copy.** Orc's #23938 saw it happen.
- **Not chosen:**
  - **A longer quiet time in place of 5 minutes.** A retry wait can last hours. Only a record of an end tells dead
    from waiting.
  - **Rewriting ADR 0056.** Its version of the text was published, and the record stays what it was for that text.
