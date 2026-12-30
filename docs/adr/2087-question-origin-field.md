# ADR 2087: Question owner and the Origin field

- Date: 2026-12-29
- Decided by: Designer-Dan2x, under Bob's per-role requirement (creator #21979, Orc #21987); questions from Kong and the change reviewer (Coord-shared #22212)
- Spec: SPEC-dan-2x-herdr-core.md §10.4, "Each seat sees only its own questions"

## What changed
Each question has one owner: the recorded asker, or the seat named in an explicit `| Origin: <seat>` field. The question record carries that origin, and one shared pure filter gives each seat its own count (`seat_questions`). The field must be the line's final ` | ` segment, spelled `Origin: <seat>` with the manifest's exact seat name. Any other occurrence is prose. An unknown seat falls back to the asker.

## Why
Each seat must see only the questions it owns. Owners must be read from a field, never guessed from prose, so the field needs one unambiguous position and spelling.
