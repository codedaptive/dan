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
