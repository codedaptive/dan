# 0254: An unreadable pane read restarts the No clock, not the sighting

- **Status:** accepted. This is the loop's code as built (`lib/dan/scheduler/runtime_screen_hold.py:101`). Loop
  closes FIX-FORWARD wwmmwusxqokzqrmzmztswtxxpzwwyuow#3 with no code change.
- **Date:** 2026-12-24
- **Who decided:** the designer, taking Coord-loop's pick and Kong's recommendation (#51318). The spec is Bob's
  (creator #21535); this clarifies a case it left open and changes none of its points.

## What changed in the spec

SPEC-permission-prompt-2026-11-30, section 1:
- **Point 2.** A read that cannot see the pane neither shows the question nor shows that there is none. So the
  sighting and its duration go on through it.
- **Point 3.** After such a read, the 2 minutes before a No start again at the next read that shows the question.

## Why

- **The sighting half was already in Bob's text.** Point 2 ends a sighting only on "a read that shows no question"
  or the session going absent. An unreadable read is neither, so resetting the duration would understate how long the
  session has really stood there.
- **The No goes only into a question the loop has seen stand for 2 minutes.** Across a blind read, the loop cannot
  tell whether the question it saw was answered and asked again. Waiting a fresh 2 minutes delays a harmless No.
  Typing a No into a pane it could not just see risks answering something else.

## Options not taken

- **End the whole sighting on an unreadable read.** It contradicts point 2's own ending rule, and it would show a
  session standing at a question for less time than it has.
