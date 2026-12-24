# 2022: a whole-repo lane gets the start brief

- **Status:** accepted. Hooks' start-brief-zone-dot (mode_start.py:101) builds it, and the docs seat brings the zone
  SPEC in line after hooks' squash publishes (SPEC v5.5 §26).
- **Date:** 2026-12-24
- **Who decided:** the designer, on hooks #4607 (Kong's sev-1 check on start-brief-zone-dot), confirming Orc-Dan2x
  #3242's order.

## What changed in the spec

lib/dan/hooks/zone_guard/SPEC.md (lines 29-30, 39-46 and 159-160): the start hook gives its brief, with the seat's
handoff line, to every lane session, both a lane on a zone and a whole-repo lane (zone `.`). Before, only a lane on a
zone got it. A session whose zone is unset keeps today's path. Nothing else a whole-repo lane gets changes: its
walls, git checks and the rest stay as the SPEC lists them. The docs seat writes it, from hooks' handed-back wording.

## Why

- **Every lane recovers from a compaction the same way.** The brief's handoff line is how a lane finds its working
  state again after a compaction. A whole-repo lane has a handoff like any other lane, and without the line it
  started cold.
- **The old limit was not a choice.** "A lane on a zone" described the code as it was. No ruling made whole-repo
  lanes go without the brief.

## Option not taken

- **Revert to zone lanes only.** A whole-repo lane would keep starting with no pointer to its handoff.
