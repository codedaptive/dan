# 0013: The pane check covers mail, and confirm_exit may answer Stay with no stop pending

- **Date:** 2026-11-29
- **Who decided:** Bob, answering Q-pane-check with option (b), relayed by Designer-Model (#21333). Written by
  Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-gortex-additions item 3.
  - "Typing into a session's pane": the check now also guards every message the harness types into a pane
    (`prompt_transport`), besides the keys that stop, compact or resume a session. The "Done when" list gains a
    test that a message is not typed into a pane whose process fails the check.
  - "How the loop applies it", point 3: with no stop pending, `confirm_exit` may answer Claude's exit dialog with
    Stay, only after the same check passes, and sends nothing else. A pending stop is answered as before.
- **Why:**
  - Mail: Kong (#21059) held that leaving mail outside the check narrowed the guard Bob asked for. Bob agreed:
    mail takes the same PID, birth-token and lock check.
  - Stay: Coord-loop (#20977) showed that a dialog that comes back after a confirmed exit, or one a person raised,
    stays open and blocks the lane. Stay ends nothing, and the identity check still guards the key.
- **What it replaces:** ADR 0009's reading that mail typed into a session is outside the check, and point 3's
  earlier text, under which `confirm_exit` answered only a pending stop.
