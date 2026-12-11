# 0141: no whole-run budget on a team that tests through ccjin

- **Status:** accepted, not built. The code is zonetool's request zone-tests-via-ccjin (`69fe5739b`, on
  zone/zonetool, not on main yet). The docs seat marks this built when it lands (SPEC v5.5 §26 step 4).
- **Date:** 2026-12-11
- **Who decided:** this follows SPEC v5.5 §1 principle 8 (ADR 0139). Bob: "a test can only run if it can be proved
  to be required; Jin will not run a test that is not needed; we have to use it correctly." zonetool raised the
  conflict (#31659), Kong agreed, and Orc-Dan passed it on (#31663). Designer-Dan wrote it up.

## What changed in the spec
SPEC-tatertot-stage5:
- **Item 5.1's table** (section 4), the row "The budget of whole runs, and the coordinator's grant": a team that tests through ccjin
  has no budget. zone-tool's `job submit` and `test` neither count its runs against `ZONE_WHOLE_BUDGET` nor refuse
  them. A team without ccjin keeps the budget.
- **Section 8 "Decided here", item 6:** it now says there is no budget on a ccjin team. Counting ccjin's `"answered": false` (map row 19), the
  earlier text, moves to "Not chosen".

## Why
Under principle 8, ccjin decides which runs are needed, and an answer from a receipt costs nothing. A budget on top of
that refuses runs that ccjin has already found required, or counts runs it would never make. zonetool's
`69fe5739b` removed the count and the refusal on ccjin teams, deleted `count_ccjin_run`, and kept the budget for
teams without ccjin. The spec now says the same.
