# 2012: Dan's output names the action, never a numbered gate or stage

- **Status:** accepted, not built; the hidden-alias promise is superseded by ADR 2029 (see amendment 1)
- **Date:** 2026-12-23
- **Who decided:** Bob, through creator (dan-2x #2697, #2698, #2722). The designer chose the names with Orc-Dan2x
  (#2716, #2726).

## What changed in the spec
- **New: SPEC-branch-flow-v5.5 §27, "Words people read".**
  - Reports, mail, transcripts, status lines, dashboards, command help, output, errors, next steps and generated
    role text name the action, never a gate or stage number. ZUT and ZIT stay.
  - The gates are named request tests, change review, join, zone integration tests, approval, landing, combined
    integration tests, publication and validation run; each stage by its section heading.
  - Each update names the change, what ran, the result, what is blocked and who acts next.
  - A numbered command gets a descriptive name (`g7-run` becomes `combined-tests-run`); the old spelling stays as a
    hidden alias.
  - Gate behaviour, machine-read formats and history do not change.

## Why
The numbers meant nothing to a reader who did not know the spec by heart, and an update that said "G7 failed" could
not be acted on without looking up what G7 was and who owned it.

## What a user sees
- Status lines, reports and command output say "combined integration tests failed" rather than "G7 failed", and say
  who acts next.
- `combined-tests-run` and the other descriptive command names appear in help; the old names still run.

## Amendment 1 (2026-12-27)

No alias is kept. The hidden alias for the old command spellings, in "What changed" and "What a user sees" above, is
replaced by ADR 2029 (no backward compatibility) and SPEC v5.5 §27 item 4: `g7-run` and `g7-check` are
`combined-tests-run` and `combined-tests-check`, the old names do not run, and callers moved in the same batch
(published 36b555c8e).
