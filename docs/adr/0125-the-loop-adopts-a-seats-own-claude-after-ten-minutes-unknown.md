# 0125: The loop adopts a seat's own Claude Code after ten minutes of unknown owner

- **Date:** 2026-12-11
- **Who decided:** creator, as a required request Bob approved (#30513; the typing ask joined it in #30562), ordered
  by Orc-Dan (#30577). Coord-loop raised the conflict with the spec (#30832); the designer wrote the line.
- **What changed in the spec:** SPEC-gortex-additions §3, "How the loop applies it to herdr sessions", gains point 8,
  "Recovering an unknown owner". Points 2 and 7 now point to it. Old points 8 and 9 become 9 and 10.
  - After 600 s of `unknown owner`, the loop reads the seat's pane process once.
  - It adopts the process when the command line is `claude` with the seat's current or an earlier session id
    (`--session-id`, `--resume`) or `--name` naming the seat, even if the process was born before the recorded start.
  - Otherwise it leaves the process alone and sends one NOTE each to the orchestrator and the creator.
  - Status shows `unknown owner` while the episode lasts, and a refused stop backs off.
- **Why:** on 2026-12-10, Orc-Dan's and the lander's records held identities from a start whose processes never took
  the panes. The live sessions were born at 10:15. The loop refused 69 deliveries and 8,233 stops over 11 hours, told
  nobody, and status showed both seats `idle`. Point 2's "a process born before the start is never recorded" left no
  way out short of a hand fix.
- **The designer's call:**
  - Coord-loop's pick (keep the adoption as built), not "adopt only processes born at or after the recorded start".
    The incident's processes were born before the start, so that rule would have adopted neither.
  - §3's reason for refusing, that a stored PID may belong to another process by then, does not apply here. The loop
    reads the process now in the seat's own pane and ties it to the seat by its command line.
  - The typing half of the order (#30562, "never type into a working seat") needs no spec line. A first delivery to a
    seat whose own transcript shows its turn has ended stays, while herdr may still show it working. That is how a
    session with background leads gets its mail (v2 D264, D351). Only a redelivery waits for herdr idle or done.
