# 0283: A row's lead from its stage, and the stage-only row

- **Status:** accepted. Loop built it (024b01d20, fda55acd0, the predicate in `dan.policy.stage_only_row`). Runtime
  repoints its ledger to the predicate (3b9e7cf0f, then the repoint).
- **Date:** 2026-12-26
- **Who decided:** the designer, on loop #57119 (answered #57120), loop #57228 (#57229) and Coord-runtime #58273
  (#58277). Kong rated the missing spec text sev 1 (Orc #58359).

## What changed in the spec (SPEC-api-retry-wait-2026-12-02)

1. **§4.6 point 6, a row's lead.** Besides an `agent-<id>` row token and a prompt naming the row's tree, the row's
   stage can name the lead as `lead <id>` at its start.
2. **§4.6 point 6, the stage-only row.** A row with no `agent-` tree token whose tree path does not exist, because
   none was given or it is gone, gets a line only when its lead is found. When none is found it gets no `LEAD NOT FOUND`
   line and ages as v1 parks it. One predicate decides it: `dan.policy.stage_only_row(trees, tree_exists)`. The
   caller answers `tree_exists`, so the policy stays pure.
3. **§6.** The tests show both points.

## Why

- **The stage form.** Coordinators write rows as `lead <id> ...` (Orc #57012). Reading only the tree token missed
  those leads.
- **Found-only.** ADR 0059's reason applies: the coordinator acts on a folder, and a row with none gives it nothing
  to act on, so a `LEAD NOT FOUND` line every round would ask for an action nobody can take. It parks as v1 parks.
- **A gone tree.** A tree path that no longer exists is no live evidence. Treating it as live would keep a row
  printing forever (Coord-runtime #58273).
- **One predicate (house rule 1).** Loop and runtime had two readings. Now both call one function, which takes the
  file-system answer as an argument (house rule 3).
