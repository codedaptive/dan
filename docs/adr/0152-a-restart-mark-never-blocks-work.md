# 0152: a restart mark never blocks work

- **Status:** accepted. Creator hotfixed it live (20261212-151651). Hooks builds it as restart-never-blocks
  (Orc-Dan #33605), and that commit replaces the hotfix.
- **Date:** 2026-12-12
- **Who decided:** creator, as a throughput fix (#33603; Bob, 2026-12-01: throughput fixes go in as creator hotfixes).
  It reverses a designer's call in ADR 0037. The designer records it here (Orc-Dan #33606).

## What changed in the spec
- **SPEC v5.5 §9 step 9, "The restart":** a seat marked for restart is no longer refused a lead start. It goes on
  starting leads, and its running leads go on.
- Nothing else in step 9 changes:
  - the loop still restarts the seat at the end of a turn once every agent it started has handed back;
  - a seat not restarted within the hour is still restarted at the end of its current turn, and its leads start
    again in their own folders.

## Why
- ADR 0037 refused lead starts while the mark stood, so that the seat would empty out and could be restarted.
- At Tao on 12-12, the codex agents' seats (engines, procio, report) were marked and busy. The hook refused every
  lead and preflight start, so their work stopped. Tao 1.2.0 did not start for about two hours, and no codex unit ran
  for the trial (Orc-Tao #33600).
- The hour's deadline already restarts a seat that never empties, so the refusal gave nothing the deadline does not.
  It only stopped work while the mark waited.
