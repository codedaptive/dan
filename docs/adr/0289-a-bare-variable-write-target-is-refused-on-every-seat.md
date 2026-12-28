# 0289: a bare variable write target is refused on every seat

- **Status:** built by hooks; this records it.
- **Date:** 2026-12-28
- **Who decided:** the designer (decision bare-var-write-target-all-seats, #61915), from Kong's uzwvopxq #55 (hooks
  #63396, Orc-Dan #63406).

## What changed in the spec (zone/docs/SPEC.md, request-doc guard)

- Outside a request folder, a write, copy or move whose last name component cannot be read (a variable, backtick or
  substitution, such as `tee "$LOG"`) is refused on every seat. Before, the spec named only the docs seat. The
  `INTERFACE` name refusal stays the docs seat's.

## Why

- The guard cannot tell where an unread name lands, so it fails closed on every seat, not only the one that writes
  docs (decision guard-unmodelled-shell-forms). The hooks code already refuses it on every seat; the spec now says so.

## Options not taken

- **Narrow the code back to the docs seat:** reopens the hole Kong found on every other seat.
