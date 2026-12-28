# 2060: An unreadable manifest leaves the team roots unprotected

Date: 2026-12-27. Decided by: creator #14962 (option A), on Coord-hooks's question #14954; recorded by the designer.

## What changed

SPEC v5.5's guard section, under "A team manifest the guard cannot read", now states option A. While the manifest
cannot be read, `team_root` is None, so the team roots leave the protected set for every session. Only the global
roots stay refused.
- The staff refusal (ADR 2049) still closes staff seats.
- The orchestrator stays open, and lanes keep their walls.
- A session with no `CODETEAM_SESSION` gets the same answer and no staff refusal.

## Why

This is the existing behaviour. Option B was a new blanket refusal of team-root writes, and it would add a check
with no failure shown, while repair and messaging must stay open. Creator closed B. A concrete case of damage
reopens the question.
