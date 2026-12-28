# 2077. First-prompt mail is taken only once the seat answers

- Date: 2026-12-28
- Decided by: Designer-Dan2x, on Coord-loop #18441 (loop ff-trial-f3, trial F3)

## What changed in the spec

herdr-core §13.4 gains a bullet: mail carried in a start's first prompt is taken once the transcript shows a model
answer stamped at or after the start (an API error after it does not undo that). It goes back to the queue when the
seat is absent `START_GRACE_S` after its start, or when a turn counted at an earlier tick ended with no such answer.
A seat blocked at a login screen keeps it until then. `first_turn_seen` is unchanged.

## Why

In the §16.7 trial a seat stopped at a login screen; its blocked status cleared the start's mail ids with no turn
involved, so request #6 showed delivered and was never retried. The spec said nothing about when first-prompt mail
counts as delivered.
