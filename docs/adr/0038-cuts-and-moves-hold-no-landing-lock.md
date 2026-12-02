# 0038: A folder cut and the moves after a publish hold no landing lock

- **Date:** 2026-12-01
- **Who decided:** Bob, 2026-12-01, through creator #22757, item (c) of the work kept in his phase plan: "two landing
  stalls: a folder cut must not hold the landing lock or the ZIT lock, and zone moves after a publish happen outside
  the landing lock". Written into the spec by Designer-CodeteamJJ.
- **What changed in the spec:**
  - SPEC v5.5 §4 step 1: a cut holds neither the landing lock nor its zone's ZIT lock. It never waits for a landing
    or a ZIT run, and neither waits for it.
  - SPEC v5.5 §9 has a new paragraph under its "Who" line. Steps 2 to 4 move zones and folders after the publish has
    released the landing lock, so the next landing never waits for a move and a move never waits for a landing. A
    hotfix's moves (§22 step 5) run the same way.
- **Why:**
  - Folder cuts took 20 to 30 minutes on aimodel and jj (creator, General 2026-12-01 14:45, from aimodel #22774 and
    #22805 and jj #22682). The cut read every test file its paths cover, following their imports, while it held the
    folder-add lock and the zone's ZIT lock. On aimodel training's cut that took 6 minutes at 3% CPU, and the zone's
    ZIT runs waited for it.
  - The landing tool moved zones after a publish inside the publish, under the landing lock (`publish_landing.py`:
    its callers hold the lock, and it calls `move_zones_onto`). The next landing waited for every zone's move.
- **The designer's calls, where #22757 is silent:**
  - "Folders are made one at a time" (§4 step 1) stays. Bob named the landing lock and the ZIT lock, not the lock that
    makes folders one at a time.
  - A hotfix's moves follow the same rule. §22 step 4's move of the base itself stays under the landing lock, as G8's
    move does.
  - A zone's move still waits for its own ZIT run (§9 step 3). That wait is on the zone, not on a landing.
- **What it replaces:** nothing in the spec. Until now it said nothing about which lock a cut or a move holds.

## Later the same day

While land built the two orders, Orc-Codeteam-jj settled two narrower points, and the designer wrote both into the
spec.
- **The zone folder's widen** (Orc #22918, on Coord-land #22917).
  - SPEC v5.5 §4 step 1 now says a cut never takes the landing lock and never waits for its zone's ZIT lock. It works
    out the folder's paths under no lock.
  - A widen of the zone's folder during a cut only tries the ZIT lock, and holds it just for that widen. While the
    lock is held, the widen is skipped, and the next ZIT run widens the folder.
  - Why: under history "mr" the widen runs `mr folder refresh`, which brings the zone folder to the zone's tip, so it
    would change a running ZIT's folder under it. The stall Bob named was the six-minute walk holding both locks, and
    a try-lock never stalls a cut.
- **The moved squash's approval** (Orc #23088 and #23192, on Coord-land #23087 and #23191, from Kong's check,
  severity 1).
  - SPEC v5.5 §9 now says re-checking a moved squash's approval and saving it at the moved commit take the team's
    approvals lock (`approvals.lock`), held only for that write. Every step that drops an approval takes the same
    lock: a send-back, a withdraw and a failed landing.
  - Why a lock: with the whole move outside any lock, the save could land after a send-back had dropped the
    approval, so a sent-back squash could land unapproved.
  - Why not the landing lock: Orc first settled on the landing lock (#23088). Land then pointed out that the landing
    lock can be held for hours, so a move would wait for a landing, against §9's "a move never waits for a landing"
    (#23191). The approvals lock guards only approval records, so the move waits for no landing.
- The widen narrows the letter of #22757 (c), where Bob said a cut "must not hold ... the ZIT lock", not its purpose.
  It is on the list for Bob's next review. The approvals lock is neither the landing lock nor the ZIT lock, so it
  leaves (c) as Bob wrote it.
