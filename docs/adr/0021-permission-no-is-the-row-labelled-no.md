# 0021: The permission No is the row labelled No, and an unconfirmed No is tried again

- **Date:** 2026-11-30
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#21686), from loop's questions on
  permission-prompt-no (#21684) and Kong's sev 1 finding there. Bob's request is creator #21535.
- **What changed in the spec:** SPEC-permission-prompt-2026-11-30 §1 point 3.
  - "No (option 2)" now reads: the choice labelled No, whatever its number. It is option 2 when the question offers
    Yes and No, and option 3 where Claude Code 2.1.328 offers 1 Yes, 2 "Yes, and don't ask again", 3 No.
  - A new bullet says what happens when the loop cannot confirm its No. It sends neither line (points 4 and 5) and
    tries the No again after another 2 minutes, for as long as the question stands. Status shows `permission prompt`
    all that time. §2, Done when, gained a line for it (Kong #21693, Orc-Codeteam-jj #21696).
- **Why:**
  - Bob's request said both "No (option 2)" and "never Yes". On a three-row question, option 2 is a Yes, so the two
    cannot both hold. His reason settles it: "No means the agent's command fails and it redoes the step safely; Yes
    could run an rm nobody checked." "Option 2" described the question he had seen. Loop answers the row labelled No.
  - The spec did not say what happens when the No does not take. Telling the session "codeteam refused a command"
    before the refusal is seen could be false. Trying again keeps to the 2-minute rule.
- **Later the same day:** point 2 gained the deck's two forms, on Coord-deck's question (#21732, Orc-Codeteam-jj
  #21734). The focus box reads `permission prompt <duration>`; the team box's row badge, too narrow for that, reads
  `prompt <duration>`, as `blocked` already works there. Neither form reads `TYPING (mail held)`, so Bob's point 2
  holds.
- **Later the same day** (Kong #21767, Orc-Codeteam-jj #21770): point 3 gained a bullet for a question still shown
  after a confirmed No. The agent may have asked again, and the loop cannot tell that from the question it answered,
  so a question still shown 2 minutes after a confirmed No is answered No again, and the lines go again once it takes.
  Before this the loop never answered again until a read showed no question, so a session could sit at a second
  question indefinitely, as Coord-tooling did for 11 h.
- **Also later** (Kong #21807, Orc-Codeteam-jj #21810): point 2 now says the status duration counts from the first
  sighting of the question, through every No and retry, and ends only when a read shows no question. The loop had
  restarted that clock at each unconfirmed retry, so the deck showed the time since the last No. Status exists to show
  how long a session has been stuck; the 2-minute clock between Nos (point 3) is separate. A session going absent
  ends it too (Kong via loop #21830, Orc-Codeteam-jj #21832): an absent session shows no question, and a restarted
  one begins a new sighting.
- **Not decided here:** whether the orchestrator should get an "outcome unknown" line when a retry also cannot
  confirm. That would add a message to Bob's request, so it waits for Bob's next review.
- **What it replaces:** the words "(option 2)".
