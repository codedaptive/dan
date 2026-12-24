# 0175: a set member publishes only by its Request line

- **Status:** accepted. The code as built: `member_published` (lib/dan/landing/publication/member_published.py) and
  land's ff-kq-accept-ends-set (5efd3bbd5, zone/land).
- **Date:** 2026-12-22
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #43007), on Kong's reading via land #43006. The
  Request-line rule itself is creator #35335 (ADR 0159).

## What changed in the spec

SPEC v5.5 §17 step 8 gains a bullet, "What counts as published": an order the set names has published only when a
published row of its zone, from a publish at or after the set was named, lists it among its squash's `Request:`
orders. Another squash of the same zone counts for nothing. The rows `accept-positions` writes count as a publish's
rows do, and a set they complete ends there. The member bullet below it points to this count.

## Why

- **The text already said it once.** Step 8's first sentence names "a squash whose `Request:` line names it"; the
  member bullet said only "has published", which could be read as any squash of that zone. One count, stated once,
  for both (house rule 1).
- **No false end.** A set exists because its members compile only together. Ending it on an unrelated squash of the
  zone would let the other members land without the side they need.
- **A hand publish is a publish.** `accept-positions` is the one writer for a base moved outside the tool (§22 step
  4); a set its rows complete is as finished as one G8 completes.
