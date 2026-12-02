# 0051: The loop ends Claude Code's API retry wait

- **Date:** 2026-12-02
- **Who decided:** Bob ordered the cure on 2026-11-19, after an outage of the same kind, to the old production team:
  - once any model call on the machine succeeds, a main session stuck on an API error gets Esc and "continue";
  - a stuck background agent is stopped by its parent and started again;
  - every action is logged.

  Creator #23781 (2026-12-02, the mail watch acting for creator while Bob is away; required) set how it is built
  for this state: the 5 minutes, the proof from a seat of the same family, the status note, the one-time NOTE to the
  orchestrator, and the NOTE naming hung helpers. Designer-CodeteamJJ wrote the details into the spec.
- **What changed in the spec:** There is a new file, SPEC-api-retry-wait-2026-12-02.
  - **The retry line.** The loop reads Claude Code's retry line (`retrying in <time>`, `attempt <n>/<m>`) in the pane
    of a working session.
  - **When the loop acts.** Once the line has stood 5 minutes and a seat of the same model family, on any team on
    the machine, has finished a turn since, the loop sends Esc. It sends a second Esc only when the input box was in
    vim insert mode and the line still stands. Once the interrupt is confirmed, the loop types the resume line.
  - **What the loop reports.** Status shows `API ERROR: <the line>` for the episode, and the orchestrator gets one
    NOTE.
  - **Hung helpers.** A helper whose call has had no answer for 15 minutes, while its family answers elsewhere, is
    named to its session in one NOTE.
  - **The ended-turn report.** The once-only report for a turn that ended on an API error stays, and is to run when
    such a turn ends.
- **Why:**
  - On 12-02, 48 seats on seven teams sat close to four hours in Claude Code's own retry wait after a 30-minute
    proxy fault, although the API answered again by 10:20.
  - The loop did nothing, for two reasons. Its check reads only a turn that has ended, and these turns had not.
    That check is also called only inside the pane-close block (`runtime_tick.py:132-135`), so it did not run at
    all.
  - **Proof from the same family.** A fault can be one model's alone. A turn that seat finished after the episode
    began is proof that a call made after the fault was visible has been answered. Proof only from before the
    episode could predate the fault.
  - **A machine-wide record.** Bob said "any model call on the machine". A team whose seats are all stuck (moot had
    26) has no proof of its own.
  - **The second Esc.** Every session runs in vim editor mode, where one Esc in insert mode only leaves insert mode.
    This was found 11-15, when aimodel's Kong was stuck. Two Escs at an idle prompt open the rewind menu, so the
    second Esc is sent only on that evidence.
  - **15 minutes for a helper.** A helper's state is read from its transcript alone, where a long answer looks the
    same as the wait.
- **Not chosen:**
  - **Turning the retry mode off.** The turn would then end on the error, and the session would sit idle with nothing
    to wake it.
  - **v1's fixed backoff and per-run cap.** Fresh proof per episode already holds every seat again if the fault comes
    back.
  - **Proof from any transcript on the machine.** That would read sessions codeteam does not run.
  - **Acting on the transcript alone for a main session.** A long answer looks the same there.
  - **The loop stopping a helper itself.** Bob gave that to the parent.
  - **Typing the resume line to a session whose turn ended on an API error.** Bob's order covers it, but creator
    scoped this build to the retry wait. It is kept for Bob's review.
