# 2056: init detaches a landing team's base checkout

Date: 2026-12-27. Decided by: the designer, recording runtime's wuji-s2 change (its order cited SPEC-land 04 and ADR
0157, which 2.x had not carried).

## What changed in the spec

SPEC v5.5 §9 step 8, *At init*: `codeteam init` keeps a landing team's base checkout detached at the base's tip,
says so in its dry run, and `status` reports no DETACHED line for it; the Backporter pushes the base with an explicit
refspec. Other teams are unchanged.

## Why

The publish already moves the live checkout detached onto the base; init now starts it the same way, so no seat
works on the base branch itself.
