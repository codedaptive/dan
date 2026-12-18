# 2003: Jin zones by kit wait until after 2.0

- **Status:** accepted.
- **Date:** 2026-12-17
- **Who decided:** creator, 2026-12-17 (dan-2x #84).

## What changed in the spec
- **§9 of `docs/design/SPEC-dan-2x-herdr-core.md`** is now "After 2.0: Jin zones by kit". 2.0 keeps the four zones
  of `jin.toml` (`bin`, `dan`, `share`, `v2`). The map of ADR 2002 waits on two answers from Jin and Ting: merge
  advice that rests on name-only uses, and whether a test that imports `model` types and `fakes` has left its zone
  (SPEC-jin §4.13).
- The rule that a new kit brings its zone line goes with the map.

## Why
- With the map joined, `ccjin prove --level rit --plan` on zone/orc refused every test declared zit that lay in no
  zone (SPEC-jin §3.10), so every landing gate would have refused (Orc-Dan2x, #79).
- The fix on offer was to mark 357 tests rit. Most of them are a kit's own tests that also import `model` types and
  `fakes`, so they would have moved from the request and zone gates to landing because of how the tool measures use,
  not because they test between kits.
- The map was asked for during a wait. Step 1 comes first.
