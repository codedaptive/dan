# 0082: The moves record is written before the first move, and a team runs one run of moves at a time

- **Date:** 2026-12-03
- **Who decided:**
  - Land built the record written first in moves-fast-after-publish, which rides land's squash `nkxpvwzu` (Orc
    #24806 and #24810).
  - Kong rated a severity 1 finding on it: a pass in another process re-moved zones that were mid-move.
  - Orc-Codeteam-jj's moves-detached order closes that with one run of moves per team (#24836).
  - The designer wrote the lines (Orc-Codeteam-jj #25149).
- **What changed in the spec:** SPEC-branch-flow-v5.5 §9 gets "The moves record", after the opening on locks.
  - **Written before the first move.** Before any zone moves, each zone the publish will move is written into the
    moves record as owed a move, and each entry takes its result as the zone moves. So moves that stop part way leave
    the zones not yet moved for the next pass.
  - **One run of moves at a time.** A pass that finds a run going moves nothing and writes nothing into the record.
    A run's results never drop an entry another publish wrote meanwhile.
- **Why:**
  - **Moves that die part way.** Before this, a zone was written into the record only with its result. A run killed
    part way left the zones it had not reached out of the record, so no pass moved them.
  - **Two runs at once.** Kong found that a pass in another process re-moved zones that a publish's run was moving,
    and wrote `later` over them. Once the moves run apart from the landing (§9's opening; ADR 0038), such a pass can
    start at any time.
  - **A second publish during the moves.** Land's own finding on the squash: a run's final save could drop what a
    second publish wrote into the record meanwhile.
- **Not chosen:**
  - **Locking the moves under the landing lock.** Bob's 12-01 order keeps the moves out of it (creator #22757 (c)).
  - **A pass that waits for the running moves.** What the running run does not reach stays in the record for the next
    pass, and waiting would hold up the queue, which running the moves apart from the landing was meant to stop.
