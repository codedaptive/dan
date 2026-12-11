# 0015: G1 runs the changed files' unit tests and the request's own tests only

- **Date:** 2026-11-29
- **Who decided:** Bob, through creator #21424 item 2 (2026-11-29 16:40): "the request check (G1) runs only the
  changed files' unit tests and the tests the order added or changed; integration tests run once, at landing."
  Orc-Codeteam-jj asked for this record (#21426). Written by Designer-CodeteamJJ.
- **What changed in the spec:** `docs/design/SPEC-branch-flow-v5.5.md`.
  - Section 4 step 3 (G1): G1 runs the unit tests of each changed file and every test the request added or changed,
    nothing more. No other ZIT or integration test runs there, even when CodeGraph names it for a changed file.
  - Section 12, the G1 row, says the same.
- **Why:** G1 used to run "the tests CodeGraph names for the changed files" as well, which can pull integration tests
  into every request check. Bob's order came from creator's test-time report. Those tests already run later:
  ZITs at G4, after the join, and integration tests once per batch at G7. Running them at G1 as well breaks section 1
  principle 2 (each kind of test runs at exactly one level).
- **How "at landing" is read:** in the spec's terms (section 2), an integration test crosses zones and runs at G7, the
  landing's test run. ZITs keep G4 as before. This change narrows G1 only. G4, G7 and G9 are unchanged.
- **What it replaces:** section 4 step 3's "plus the tests CodeGraph names for the changed files".
