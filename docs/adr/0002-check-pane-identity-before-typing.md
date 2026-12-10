# 0002: Check a pane's identity before typing into it

- **Date:** 2026-11-28
- **Who decided:** Orc-Codeteam-jj (#20589, runtime #20569), under SPEC-gortex-additions item 3 (Bob via
  Bob-chat-session #20378). Written by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-gortex-additions item 3 gains "Typing into a session's pane".
  - Before typing `/exit`, runtime checks two things. The named tmux pane's process must be the recorded PID, or a
    process in its process group. Its start time must match the recorded one.
  - Otherwise nothing is typed and the record says `unknown owner`.
  - The `/compact` and resume sends take the same check later.
- **Why:**
  - A key typed into a pane is a stop like a signal: `/exit` ends whatever session holds the pane.
  - After a restart, a pane name can point at another session, the same stale-PID risk item 3 guards against.
  - The pane's process is often the shell or a child of the recorded process, so the check accepts the recorded
    process group, with a matching start time.
- **Not chosen:** checking the PID alone, which item 3 refuses; checking only the pane's name.

Note, 2026-12-09 (Coord-runtime #29319, from Kong on type-all-owner-check): SPEC-gortex-additions §3 now says which
record takes `unknown owner`. It is where the tool keeps its state for the session: the loop's session record, and
`codeteam-continue`'s entry in `continue-state.json`, beside its `continue.log` line. `type-all` keeps no state by
design, so its printed line is its record. A log line alone is not the record of a tool that keeps state.

Note, 2026-12-10 (Coord-runtime #29650, from Kong on runtime's uynmnqpk): the same bullet now says that
`codeteam-continue` clears the `unknown owner` mark from an agent's entry once a later check finds the recorded owner
again, as runtime built it (`continue_tool/main.py:52`) and as wmynyyos#16's test pins. The entry is the agent's
state, and a state record says what is true now; the `continue.log` line keeps the history. Not chosen: keeping the
mark until the next start, as the loop's adoption rule does for a session with no identity. That would leave a
matched agent reading as unowned in the one place that records its state. The loop is not changed by this.
Kong then found the line read as if any pass cleared the mark (ryvyuzmr, Orc-Codeteam-jj #29802). `codeteam-continue`
checks an agent's owner only when it is about to type: after the error line, the draft check and the hourly cap
(`continue_tool/main.py`). So the bullet now says that an agent those tests stop is not checked, and keeps its mark
until a later check is made. That is the code as built, and it checks no process it would not type into.
