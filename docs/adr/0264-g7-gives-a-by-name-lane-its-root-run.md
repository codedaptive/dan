# 0264: G7 gives a reached by-name lane its root run, and a step that selects nothing follows G4's rule

- **Status:** accepted. Land built it in g7-hooks-zero-selected (zone/land f999e3d54, 12bcd3d21, 59bf8324d,
  3d921e513).
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed a65117a5 (g7-by-name-lane-root, #54001), taking land's
  pick (a).

## What changed in the spec

zone/docs/SPEC.md, the G7 integration steps:

1. **A reached by-name lane with loose tests runs its root run.**
   - G4 and G7 share `zone_integration_steps`.
   - A lane with no `test` command whose owned tests lie in none of its integration roots (the kinds switch on) gets
     G4's one root run at G7 when its zone is reached. It never gets a step over a fixture folder alone.
   - Narrowing is still by zone, so a lane that is not reached runs nothing.
2. **A G7 step that selects nothing follows G4's rule.** A step that exits 0 with `NO TESTS` as its only verdict
   fails G7 when its zone holds an integration test file, and passes when it holds none.

## Why

- **There was nothing to narrow by.** "Each zone runs its integration group over the roots the files reach" assumes
  the tests sit in roots. The hooks lane owns its tests by glob, loose in the tree. Its only root-shaped step was
  `zone/tests/hook_cases`, a fixture folder. So G7 ran that folder, selected no tests, and passed without testing
  the lane. G4 already has the answer for this shape: one root run. G7 uses the same planner, so it now gets the same
  step.
- **Option (b) would rebuild the bug.** Narrowing a loose-tests lane to "the files reached" needs a test-level
  selection that only `test_owners` or `rit_selector` provides. Without them, the narrowed set can be empty, which is
  the silent pass this fixes.
- **A step that selects nothing proves nothing** (§1: missing evidence never counts as a pass). Bob's G4 rule (creator
  #25410 (2): "Only a zone with no tests at all may pass with none") is the same principle. G7 takes it whole,
  including its exception, so a reached zone with no integration tests still passes.

## Option not taken

- **(b) Narrow a by-name lane's G7 to the files reached.** No selection exists for that shape without `test_owners`
  or `rit_selector`. Where a team sets either, the existing narrowing already applies.

## For land

Land's Chose fails a step "only when NO TESTS is its only verdict". That matches item 2 only if a reached zone with
no integration test file builds no step, or its step passes. Land confirms the build does one or the other, or adds
the row.

## Amendment 1 (2026-12-25): G7 takes G4's whole selected-nothing rule, a missing step included

- **Who decided:** the designer, on Orc-Dan's decision needed g7-file-no-step (#54116, from land #54115, sev 3),
  taking Orc's pick (a).
- **What changed (zone/docs/SPEC.md, G7 integration steps).**
  - A reached zone has selected nothing when G7 builds no step for it, or when every step it ran ends `NO TESTS`.
  - Either way, it fails when it holds a test file of the kind G7 asked of it, and passes when it holds none.
  - The kind is its integration tests. Under `[land] rit_selector`, a reached zone that owns no changed file is asked
    only for its RITs, so only a RIT file counts there.
- **Why.**
  - Item 2 already said G7 takes G4's rule whole, and then named only the `NO TESTS` half. A zone that holds an
    integration test file but gets no step is the same silent pass by another road. G4 counts it in
    `selected_nothing_cause`, and one selection rule for both gates is house rule 1's point.
  - *The kind asked for, not every test file.* Under `rit_selector`, a reached zone that owns no changed file is
    meant to run only its RITs. Failing it for holding ZITs that G7 never asked for would turn intended narrowing into
    a red gate.
- **Option not taken.**
  - *(b) Keep only the `NO TESTS` rule.* That leaves the no-step road to a silent pass open.

## Amendment 2 (2026-12-25): the selected-nothing rule is a Jin 1 rule

- **Who decided:** the designer, on Orc-Dan's decision needed g7-no-step-jin2 (0c9a3db1, #54265), taking Orc's pick
  (a). Land's g7-file-no-step (df6adb49a) already skips `jin = 2` teams.
- **What changed (zone/docs/SPEC.md, G7 integration steps).** The selected-nothing rule holds for a team whose gates
  have not switched to Jin 2.0. On a `jin = 2` team, G7 is one `ccjin prove` with no steps, and its exit 0 passes even
  when nothing needed to run.
- **Why.**
  - *The spec already said so.* SPEC v5.5 §1 principle 8, "The exits": "0 passes, also when nothing needed to run",
    and on a switched team that bullet governs. Item 2 and amendment 1 named steps and `NO TESTS` verdicts, which a
    Jin 2.0 G7 does not have, so the line only makes the reach plain.
  - *Jin alone selects tests.* Under Bob's correction via creator #54175, "Jin alone determines test impact and
    selection". If Dan failed a Jin 2.0 proof because it selected nothing, Dan would be making its own test pick on
    top of Jin's.
- **Option not taken.**
  - *Apply the rule to a Jin 2.0 proof as well.* There is no step or verdict to read, and the check would second-guess
    Jin's selection.
