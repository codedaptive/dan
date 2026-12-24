# 0086: A zone that holds tests and selects no check fails

- **Date:** 2026-12-07
- **Who decided:**
  - Bob, through creator #25410 (2), REQUIRED: a zone test that selects no checks for a zone that has tests "must
    fail. Only a zone with no tests at all may pass with none."
  - Orc-Codeteam-jj asked for the spec lines and sent the build to land (Orc-Codeteam-jj to Designer-CodeteamJJ,
    2026-12-07 04:03).
  - The designer chose how "holds a test file" is read and wrote the text.
  - The orc zone's check lists follow Orc-Codeteam-jj's recommendation (#25451): a zone check that runs its RITs, not
    an exemption.
- **What changed in the spec:**
  - SPEC v5.5 §6 step 2: a G4 that selects nothing to run passes only when the zone holds no test file at all. This
    holds on every team, whether it runs ccjin or not.
    - On a team without ccjin, G4 has selected nothing when it builds no zone-test step, or when every step's test
      record says `NO TESTS`. Both pass only in a zone with no test file (Orc-Codeteam-jj #25586, from land's build).
    - SPEC-build-job-exit §3 item 4 points to it beside exit 8, and §4 gets land's tests for both cases.
  - SPEC-tatertot-stage5 §2, G4, "A zone with no zone check":
    - G4 records `no zone tests` and passes only when the zone has no zone check id **and** holds no test file.
    - A zone with no zone check id that holds a test file fails G4. The failure names the zone and its first test
      file, and says the zone needs a zone check.
    - The new "Holds a test file" item defines the test: `share/codeteam_test_file.py`'s `is_test_file`, with the
      team's `test_globs`, over the zone's own files in the tree G4 tests. For a folder zone, those are the files
      under its folder, less the nested zones' folders. For an owns zone, they are the files its owns entries match.
  - SPEC-tatertot-stage5 §1, "No check at a level": it points to that condition.
  - SPEC-tatertot-stage5 §1, "An owns zone's check lists": the orc zone, which has no lane entry, takes its lists from
    the manifest's top-level `orchestrator_jin_checks`, in a lane's shape.
    - codeteam-jj's orc zone lists `tests-integration` at `zone`, the check that runs the RITs it owns.
    - §2 G4's owns-zone line points to it.
  - SPEC-build-job-exit §3 item 4: a caller that reads zone-tool's exit 8 decides by the zone the step tests.
    - The step is skipped when the zone holds no test file.
    - The step fails when the zone holds one.
    - "The last verdict wins" reads exit 8, and make's 2 with the SKIPPED line last, as a step that ran no check, and
      then applies the same rule.
    - §4 gets land's tests for both outcomes and for G4.
- **Why:**
  - **The hole.** ADR 0007 made G4 learn "no zone check" from the zone's check ids alone. ADR 0054 made land record
    zone-tool's exit 8 as skipped. Neither asked whether the zone had tests.
    - On 12-07, `codeteam-land zit AriaMcpKit` on moot printed `no zone tests`, then PASS on zone tip 45364f09.
      AriaMcpKit holds Swift `Tests/Integration/` and Rust `tests/integration/` (Orc-Moot's evidence for creator
      #23707).
    - So a zone's squash went up with its tests never run, and the pass removed its request folders.
  - **Why by path, with the shared test-file test.** `is_test_file` is already the team-wide answer to "is this a
    test file". Land reads it for reach (`landing_list.py`, `g7_owner_zones.py`), and teams extend it with
    `test_globs`. It reads paths only, so it needs no run and no ccjin call. It sees every remaining team's test
    layout: Swift `Tests/`, Rust `tests/`, Python `tests/` and `test_*.py`, and `__tests__`.
  - **Why the whole zone, not one test group.** Bob's words are "no tests at all". A path does not say which group a
    test belongs to. Counting only one group's files would let some zones that hold tests pass with none, and the
    freeze allows no spec change that lets work through with fewer tests (creator #25410 (4)).
  - **Why the orc zone gets a check.** codeteam-jj's orc zone owns the RITs (`tests/integration`), `tests/validation`
    and `tests/unit/test_gates_integration.py` (manifest `orchestrator_owns`). It had no check ids, so `zit orc`
    printed `no zone tests` and passed. Under this rule it would fail, and no orc squash (specs, ADRs, manifests)
    could go up (Orc-Codeteam-jj #25451).
    - Running its RIT check at orc's G4 adds a run and lets nothing through.
    - A receipt answers the check when the squash changes nothing it covers. `tests-integration` covers `bin/`,
      `share/`, `zone/zone*`, `roles/`, `teams/`, `v2/` and `tests/integration/`, not `docs/`. So a squash of specs
      and ADRs alone needs no new run, when the receipt G7 or G9 left for those covered files on main is there.
    - A squash that changes a manifest or a RIT runs them before it goes up.
  - **The value is set by creator.** The ids are a team setup value, which product.md gives to creator with no wait
    on Bob. They carry out Bob's item (2) and add no check rule. They must be in the manifest no later than land's
    code that reads them, or orc's G4 fails.
- **Not chosen:**
  - **Exempting the orc zone, or tests whose own gate is G7 or G9.** That lets a zone that holds tests pass with none.
    It is latitude, which is Bob's alone (creator #25410 (4)).
  - **Running the zone's folder as one command check when it declares no zone check,** and passing on ccjin's
    `no tests`. That adds a run to every such G4, and a test command that misses its tests would still pass vacuously.
  - **Leaving zone-tool's exit 8 to fail on its own.** zone-tool cannot know the zone's tests from one target, and
    land already reads the 8. So the decision is made where the step's zone is known.
- **Known limit:** a test written inside a source file, such as a Rust `#[cfg(test)]` module in place, is not seen by
  a path test. A zone whose only tests are written that way reads as holding none, as it did before this change.

## Amended 2026-12-08: only integration test files count

- **Who decided:** Bob, through creator #26260, REQUIRED (moot #53108 point 1). The zero-check rule counts only
  integration-group test files. A zone that holds integration tests and names no zone check still fails. A zone that
  holds only unit or validation tests passes with `no zone integration tests`, and its unit tests still run at G1,
  so no test is skipped. The designer wrote the text and chose how a file's group is read.
- **What changed in the spec:**
  - SPEC v5.5 §6 step 2, SPEC-tatertot-stage5 §1 ("No check at a level", "The orc zone") and §2 (G4, "A zone with no
    zone check"), and SPEC-build-job-exit §3 item 4 and §4: "holds a test file" becomes "holds an integration test
    file".
  - SPEC-tatertot-stage5 §2's "Holds a test file" becomes "Holds an integration test file". It is a test file by
    `is_test_file`, as before, whose path below the zone holds a folder named `integration`, in any case.
- **Why:**
  - **The cost.** The rule failed 12 moot lanes that hold only unit tests, among them ContextDistillLib and
    SubstrateTypes. ContextDistillLib's M3 squash was waiting on it.
  - **Why the whole-zone reading above no longer stands.** G4 runs ZITs. A unit test's gate is G1, so a zone with no
    zone check and only unit tests skips nothing at G4. The freeze argument ("Why the whole zone, not one test
    group") is answered by Bob's own decision, and the hole it closed, AriaMcpKit's integration tests passing under
    no check, stays closed.
  - **Why a folder named `integration`.** Rule 11 keeps the groups in folders (`unit`, `integration`,
    `validation`), and that is the only group mark a path carries. AriaMcpKit's tests sat in Swift
    `Tests/Integration/` and Rust `tests/integration/`, which this test sees.
- **Known limit:** an integration test kept in a folder of another name is not seen, and that zone reads as holding
  none. Example: tessera's cross-zone folders `crates/tessera/tests/<lane>/`, which are RITs that G7 runs anyway.

## Restored 2026-12-23

The 12-12 docs merge a5963b307 put the old "holds a test file" wording back into zone/docs/SPEC.md's G4 paragraph,
with no ADR, while SPEC v5.5 §6 step 2 kept the amendment. Land's zit-zero-selected-refused followed the zone SPEC, and
under it 13 of 14 aimodel zones would have failed G4 (land #43647). The designer restored the amendment's wording there,
on creator #43651, which confirms Bob's REQUIRED #26260: only integration test files count. Nothing was decided anew.
