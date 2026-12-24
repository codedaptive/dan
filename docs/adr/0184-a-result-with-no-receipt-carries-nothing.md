# 0184: A G4 that selected nothing carries nothing, and a `jin = 0` pass carries on a selection fingerprint

- **Status:** accepted. Land fixes the false carry with regression rows for a zero selection that never carries, for a
  change to the owned folders or test command that selects again, and for an old record with no fingerprint
  (creator #43712, Coord-land #43740). Land wires `zit <zone> --fresh`, which the usage line and §6 step 2 already
  name and the parser does not take.
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering creator #43712 from Aimodel #46825, and Coord-land #43740).
- **Amended 2026-12-23**, before it landed. The first text said "a result with no `proven` receipt behind it carries
  nothing". Coord-land #43740 showed that would end every carry on a `jin = 0` team (Dan and aimodel), where G4's
  record is the only evidence (Bob, 2026-12-21, "`[land] jin = 0` decides alone"). Every G4 there would run in full,
  about 50 minutes for land.

## What changed in the spec

1. **SPEC v5.5 §1 principle 7, the test-result bullet.** A G4 that selected nothing carries nothing (§28 step 1).
   Every G4 selects afresh. On a `jin = 0` team a pass carries only as §6 step 2 says.
2. **SPEC v5.5 §6 step 2, a new bullet.** On a `jin = 0` team a G4 pass carries to a new zone tip only when it ran
   at least one test and its recorded selection fingerprint matches the one worked out at the new tip. The
   fingerprint covers:
   - the lane's owned folders and lane record;
   - `test_globs` and `root_files`;
   - the integration and skip keys;
   - the steps with their test command (manifest and `team.json`);
   - the integration test files at the tip.

   A zero selection, or a record with no fingerprint, carries nothing.
3. **SPEC v5.5 §6 step 2, `zit <zone> --fresh` on a `jin = 0` team.** It runs again each selected step whose last
   record is not a pass. A pass with a matching fingerprint still answers, as a `proven` receipt does on a ccjin team.

## Why

- **What happened.** At aimodel's aa09381f5, Model-Oracle's G4 selected no integration test and passed. Aimodel then
  added two integration test files to the lane's owned folders and set an explicit test command in the manifest and
  `team.json`. The next G4 carried the zero-test pass because the reach had not changed, so the new tests never ran.
- **Principle 7 and §28 step 1 already forbade a zero carry.** A result carries only over unchanged inputs, and
  missing evidence never counts as a pass. The spec had left the inputs of a `jin = 0` carry unnamed, and land keyed it
  on the reach alone. The fingerprint names them.
- **`--fresh` keeps the charter's always-true 7.** A check runs again only when its inputs changed or its last run
  failed. A full rerun under `--fresh` would rerun passed work with unchanged inputs, which rule 10 forbids. An old
  record that predates fingerprints carries nothing, so a plain `zit <zone>` already re-verifies Model-Oracle.
- **Correction.** The designer's first answer to creator #43712 named `ccjin prove --level zit --fresh` as a fresh
  path. ccjin prove has no `--fresh`, and the zone runs `jin = 0`. The fresh path is a plain `zit <zone>` once land's
  fix is in.
