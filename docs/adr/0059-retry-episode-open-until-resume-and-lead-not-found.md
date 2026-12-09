# 0059: After its Esc, a retry episode stays open until the resume line; a lead the patrol cannot find is LEAD NOT FOUND

- **Date:** 2026-12-02
- **Who decided:** loop picked both (#24028). Orc-Codeteam-jj confirmed them, the episode from §2.3 (#24031), and
  asked for the spec lines (#24032). Designer-CodeteamJJ wrote them in.
- **What changed in the spec** (SPEC-api-retry-wait):
  - §1.3: once the loop has sent its Esc in an episode, the line gone no longer ends the episode. It ends when the
    loop types the resume line, or the session is absent.
  - §2.3: while the line stands, the loop sends the keys again after 5 minutes, as before. A read that shows the line
    gone while herdr still shows the session `working` confirms nothing either: no more keys, nothing typed, a new
    read at each pass, and the episode stays open.
  - §4.6: a lead the patrol holds a row for, whose helper is among none of its coordinator's current helpers, gets a
    `LEAD NOT FOUND` line naming the row. The patrol searches no earlier session id, and the line never calls the
    lead dead.
  - §6: rows for both. The row on retrying an unconfirmed interrupt now covers only a line that still stands. The
    stale row "a helper transcript last written before the session's current start is not named" now says such a
    helper is not named hung and is named dead, as §4.4 has said since ADR 0058.
- **Why:**
  - **The episode.** Ending the episode when the line was gone, while herdr still showed `working`, left a session
    idle with no resume line when the interrupt took late. A second Esc into a session that may be at work could
    interrupt real work, so no more keys are sent. The cost accepted: a session whose own retry went through at the
    same moment gets the resume line once it goes idle, and that line only asks it to continue.
  - **LEAD NOT FOUND.** A coordinator that was cleared runs under a new session id, and its earlier helpers sit
    beside the old transcript. Before this change such a row got no line at all. The row names the folder, and the
    folder is what the coordinator acts on.
- **Not chosen:**
  - **Searching the seat's earlier session ids** for the helper. Loop's pick leaves it out, because the row already
    names the folder.
  - **Calling such a lead dead.** The patrol holds no record of its end. A second lead started beside a live one is
    the costly mistake (ADR 0058).

## Note, 2026-12-09: how the patrol finds a row's lead (loop #28819, Orc-Codeteam-jj #28821)

- **What changed in the spec.** SPEC-api-retry-wait §4 point 6 gets "A row's lead". It is the coordinator session's
  helper that a row token names as `agent-<id>`, or whose first or any later prompt names the row's tree, a
  `SendMessage` resume included. The most recently written one wins. A row whose stage starts with a wait word
  (blocked, waits, waiting, held, handed, accepted) gets no lead line.
- **Who decided.** Bob approved the order, patrol-false-positives, through creator #26919 (item C), and Orc cut it
  (#26924). Loop built it (pyprksxx 88943094), and Orc asked for the line (#28821). The designer wrote loop's text
  while Bob is away.
- **Why.** The patrol matched a helper by its first request folder only, so a live lead working in a second folder
  got `LEAD NOT FOUND`. A row staged "waits for <what>" still counted as past queued with no live lead (tessera
  #26492 and #26609, moot #26613; Orc-Codeteam-jj #26924). The wait words are the ones the patrol already skips
  elsewhere.
