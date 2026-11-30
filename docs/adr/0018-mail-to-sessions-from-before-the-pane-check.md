# 0018: Mail still reaches a session started before the pane check

- **Date:** 2026-11-30
- **Who decided:** Bob, answering Q-unrecorded-mail with (b), through Designer-Model #21630. The question came from
  loop's gortex-pane-check-b (Coord-loop #21393, Orc #21394). Written by Designer-CodeteamJJ.
- **What changed in the spec:** `docs/design/SPEC-gortex-additions-2026-11-28.md` item 3.
  - "Typing into a session's pane" names the one exception, and says that the `/compact`, `/clear` and resume sends
    are messages, so they take the check now. It no longer says they take it "later".
  - Point 7: a session running from before the change, with no recorded identity, gets every message, `/compact`
    included, with a log line each time, until its next start. From then on it is guarded like any other. Publishing
    the change restarts no session.
  - Done when gains a test for that mail.
- **Why:**
  - Every session already running when the change publishes started long before it, so point 7 gives it no identity.
  - Under the check as written, its mail, `/compact` included, would be held. Point 7 never stops such a session, so
    it would never restart and gain an identity.
  - The other option was to restart the loops and every seat on every team at publish. Bob chose not to.
- **Later the same day** (Designer-CodeteamJJ, on Orc-Codeteam-jj #21760 from loop #21756; loop's code unchanged):
  - Point 7 now says the keys the loop sends only so that mail can be typed (the Esc out of the background-tasks list,
    the walk back to `main`) go with the mail. `deliver` runs the identity check before `screen_hold` sends any key,
    so these keys pass or fail with the mail they serve. Every other key keeps the strict check.
  - SPEC-permission-prompt point 6 now says such a session's permission question is never answered No: the No is not
    mail, and Bob's (b) exempts mail only. The session waits for a person, the blocked alert still goes out, and this
    ends at its next start. Typing a key that is not mail into a pane whose process is unknown is what item 3 exists
    to stop. This is on Bob's next review, because it meets his permission-prompt request.
- **What it replaces:**
  - Item 3's rule as written by ADR 0013, under which every message to a pane whose process fails the check is held,
    with no exception.
  - The sentence "The `/compact` and resume sends take the same check later".
