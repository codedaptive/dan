# 0065: A run of one file, or of a folder that is no zone's, is one command check

- **Date:** 2026-12-03
- **Who decided:** creator's rule (#23716, required). Orc-Codeteam-jj ordered it built (#23718), and zonetool built
  it in test-one-widen-to-covers. Designer-CodeteamJJ wrote the spec line on Orc #24244 (answered in #24246), from
  zonetool #24243.
- **What changed in the spec:** SPEC-tatertot-stage5 §1, "The level a test group runs", the line on the checks a
  target names.
  - **Was:** for any other folder or file, "the checks ccjin's status selects for it at that level".
  - **Is now:** any other folder or file runs as one command check, `ccjin run -- <command>`, under the run's
    group. The command is the team's test-one command for a file, or its test command for a folder. Only those tests
    run, ccjin keeps the receipt, and no check is selected by what it covers.
- **Why:**
  - **Under ccjin 0.4.0, selecting by cover runs whole suites.** One file of `zone/tests/integration` became
    `ccjin run zone-tests-integration-land zone-tests-integration-shared`, two whole suites, stopped at 33 minutes.
    On moot, a narrowed `make zone-test-one` ran a whole unit check past 30 minutes (creator #23746).
  - **A request check runs the unit tests and the order's own tests.** Integration tests run once, at landing
    (rule 11).
  - **The code already does this.** The spec still described the old selection.
- **Not chosen:**
  - **Selecting by what a check covers,** the old line.
  - **Naming the covering checks by id.** It still runs every test in them, not the one file asked for.
- **Not changed:** SPEC-tatertot-stage5 §1's citation of SPEC-build-job-exit §3 item 4 for "no check to run". That item
  defines exit 8, and the fresh-record rule is item 5.
