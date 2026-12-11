# 0053: Mail reaches the sessions named in TO, on every channel of the team

- **Date:** 2026-12-02
- **Who decided:** Creator #23789 (2026-12-02, the mail watch acting for creator while Bob is away; required) asked
  that a lane-channel message also reach the sessions named in TO, and that names match without regard to case, or
  that a name matching no session be refused. Designer-CodeteamJJ wrote the details and chose between the two.
- **What changed in the spec:** There is a new file, SPEC-mail-to-named-sessions-2026-12-02, for `codeteam say`.
  - On general, a lane's channel or an assistant's channel, a message reaches every session named in TO, as well as
    the channel's own readers.
  - A name in TO matches a session without regard to case.
  - Link channels are unchanged, and the sender never gets its own message.
- **Why:**
  - `codeteam say` delivered a lane or assistant channel's message to the channel's owner and the orchestrator only,
    and ignored TO. A coordinator's `READY Kong` on its lane's channel never reached Kong. Squashes sat unreviewed for
    up to 3 h 25 min on 12-02 (jin #4526, htao #2817, tao #5117), and twice on 12-01 (htao #2540, #2570), while the
    record read `READY Kong`.
  - `session_of` matched names by exact case. So tao #5117's `kong` would have reached nobody, even on general.
  - `codeteam2 say` already reaches the named session on any channel, and matches a session's display name without
    regard to case. The two commands now agree.
- **Not chosen:**
  - **Refusing a name that matches no session.** On these channels, a message the orchestrator did not send always
    reaches the orchestrator. So a name that matches nobody still leaves the message with a reader. Case was the fault in every case.
  - **Changing which `say` the coordinators' role files name.** That is process, and team codeteam's.
