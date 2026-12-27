# 2055: The deck's promote age comes from the publish record alone

Date: 2026-12-26. Decided by: the designer (deck-promoted-age, option a), on Coord-deck's hold.

## What changed in the spec

The deck's `promoted_age_s` is the seconds since the newest publish row in `v55-published.jsonl`, or none when no row
has a readable time. The deck no longer reads `landed.log`. The docs seat brought `lib/dan/deck/SPEC.md` in line.

## Why

Nothing writes a promote row any more, so `landed.log` was a dead source.
