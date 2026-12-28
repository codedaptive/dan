# 2066: A zone moves with its request folders open

Date: 2026-12-28. Decided by: Bob, option (a) of zone-move-open-folders (creator #15690); recorded by the designer.

## What changed

SPEC v5.5 §9 step 3: after a publish, every clean zone moves onto the new origin even with request folders open.
The move leaves those folders untouched. Each one is rebased onto the zone's current tip at its next join, and a real
conflict shows at that join. The wait for open folders to join is removed from the moves' waits. A zone still waits
for its own ZIT run and for a squash of its own that a running landing holds.

## Why

A zone with one long-running request stayed on the old base, so every other request cut from it started stale and
its next squash waited. The join already rebases a request that is behind its zone, so moving the zone loses nothing.
Unlanded work is kept, and a conflict surfaces where a lead can resolve it.

## Implementation

The landing tool's moves stop skipping zones with open folders, and Dan 1.x's implementation is reused where it
applies. The behaviour is checked against 1.x, and any gaps that remain are reported.

## Amendment 1 (2026-12-28, land #15721)

A move also waits for the zone's change lock. This is the short step lock that a squash, a fold, a withdraw, a
restore, a docs landing, a ZIT folder step and a join hold while they write the zone's branch. Without it, a move
could rebase a zone while one of those steps writes it. The lock is not a wait on open folders, so Bob's option (a)
stands. Land's pick, ruled by the designer.
