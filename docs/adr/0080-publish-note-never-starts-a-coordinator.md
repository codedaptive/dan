# 0080: The publish NOTE "it changes your code" never starts a coordinator

- **Date:** 2026-12-03
- **Who decided:**
  - Creator's mail watch, acting for creator while Bob is away, asked whether a sleeping lane must be started only to
    read this NOTE, or can get it with its next start (#25036). It did not order either.
  - Orc-Codeteam-jj recommended that the NOTE wait for the lane's next start and not wake it (#25037).
  - The designer agreed and wrote the lines. Land sends the NOTE that way; loop gives `codeteam2 say` the means.
- **What changed in the spec:** SPEC-branch-flow-v5.5 §9 step 1 gets three bullets.
  - **The rule.** The NOTE reaches a coordinator whose session is running at once, as now. A coordinator whose session
    is not running gets it once its session runs again, and the loop never starts a session for it.
  - **The mechanism.** The loop already holds the orchestrator's `all` this way
    (`v2/codeteam2/scheduler/runtime_tick.py:156`).
  - **Unchanged.** The move's messages (step 3), conflicts included, and every other message to a lane start it as
    before.
- **Why:**
  - **A sleeping lane has nothing to do for this NOTE.** The tool moves its zone after the publish (§9 step 3), and
    G4 runs again before its next squash (Stage 3 step 5). Rule 7 in `rules/global.md`: a message is sent only when it
    changes what the receiver does.
  - **Each start is a draw** (loop #24953). After moot's 13:35 publish on 12-03, the loop started 34 sleeping
    coordinators, one at a time, at load 165 to 220, only to read this NOTE. 17 lacked `request-lead`, and 9 still
    lacked it after their resume, so they could not start a lead (creator #25036). One start per zone per publish is
    where they came from.
  - **The coordinator still learns of it** when it next runs, before it plans its next order.
- **Not chosen:**
  - **A ride-along** (the store's `ride`). It would wait for other mail even for a running coordinator, so a
    coordinator in the middle of a request would learn of the change late.
  - **Not sending the NOTE to a sleeping lane at all.** Its next order may build on the code that changed.
  - **The landing tool checking whether the coordinator is running.** The loop knows which sessions run; the landing
    tool does not.
  - **The same for the move's messages.** A zone that was not moved, or moved with conflicts, has files to resolve
    before its next squash, and that was not asked.
