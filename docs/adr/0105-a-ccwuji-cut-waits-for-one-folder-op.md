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

Designer-CodeteamJJ, on Coord-land #27331 (Kong agreed the pick).
