# 0105: A ccwuji cut waits for one folder operation, never a landing

Date: 2026-12-08

## What changed in the spec

SPEC v5.5 §4 step 1: on a ccwuji team, a cut waits for Wuji's folders lock only while one folder operation holds it
(a landing's move widen is one), with no deadline; never for the landing lock, a ZIT run or a landing's gates.

## Why

Wuji serialises folder operations under one lock, and a landing's move widen (`move_zones_onto` -> `ccwuji folder
refresh`) holds it for one operation. Land's folders-lock-wait (Orc #27265) makes `wo-cut` wait for it rather than
fail. The wait is bounded by one operation, so "a cut waits for no landing" still holds in substance; the spec now
says so exactly. No check is dropped.

## Who decided

Designer-CodeteamJJ, on Coord-land #27331.

Later, on 12-08 (Coord-land #27601, order zit-folders-lock-wait, Orc #27585): the wait was written for a cut only, so a
ZIT run refused "nothing ran" whenever another zone's folder operation held Wuji's folders lock (orc 8 times, land
twice). §4 step 1 now gives a ZIT run the same wait, with no deadline. It takes its zone's ZIT lock for each try only
and releases it while it waits, so it holds nothing while it waits and no join, squash or move of its zone queues
behind it; the zone folder's first-use add waits the same way. The jj-era line "a ZIT run waits at most for one widen"
already let a ZIT run wait for a folder operation; this says how under Wuji. No check is dropped: the run runs instead
of refusing.
