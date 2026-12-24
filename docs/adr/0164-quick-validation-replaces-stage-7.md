# 0164: quick validation replaces Stage 7, and a ZUT reaches the level below through a stand-in

- **Status:** accepted, not built. Creator sets each team's `validate` line. Land stops Stage 7 for a team that names
  one.
- **Date:** 2026-12-17
- **Who decided:** Bob, through creator #35570 (2026-12-17). He answered the designer's #35320 items 4 and 6, on the
  house design rule against rule 11, and on rules 16 and 11 under Jin 2.0.

## What changed in the spec
- **§2 Terms, ZUT.** A ZUT reaches the level below only through that level's interface, with a simple stand-in. One
  contract test suite per interface runs against every implementation and every stand-in.
- **§2 Terms.** A new row defines quick validation. Full build and test is none on a team whose manifest names
  `validate`.
- **§10, a new opening block: "Quick validation replaces this stage".**
  - Once a tool ships its first version, its team writes a small validation suite that exercises the program doing
    its real job.
  - Quick validation, an hour at most, is the gate between `candidate` and `main`.
  - The manifest names its command in one line. The orchestrator runs it before the candidate-to-main push and
    records the result in the push message.
  - The line is a top-level key of the manifest, outside every table; `[land.validate]` stays the validation tier's
    table (added on Coord-land #35660, the designer's ANSWER #35664).
  - A hotfix does not wait for it.
  - No RIT runs again.
  - Long runs on released code are run by hand.
  - Benchmarking is moot's own harness.
  - On a team whose manifest names `validate`, Stage 7 starts no run and there is no G9.
- **§12.**
  - The G9 row says the same.
  - On such a team, `promote` takes any `develop` commit (step 1).
  - The live checkout's `main` has passed quick validation (step 4).
  - No REQUEST follows a G9 pass; the publisher promotes by hand (step 5).
  - A hotfix's publish does not wait for quick validation (step 6).
  - "Tested clean" counts quick validation in place of G9 (step 8).

## Why
- **The house design rule's tests 5 and 6 govern.** Bob: "the house rule wins". A unit test reaches the level below
  through its interface with a stand-in, kept honest by one contract suite per interface.
- **Validation is redefined.** Bob, in seven points:
  1. Once a tool ships its first version, its team writes a small validation suite that exercises the program doing
     its real job. Later runs show it behaves the same, or that a change was intended.
  2. Quick validation, an hour at most, is the gate between `candidate` and `main`.
  3. Hotfixes go to `main` through the existing hotfix step without waiting for validation.
  4. There is no full RIT rerun; Jin's proofs cover it.
  5. Benchmarking is moot's own harness, an optional deep validation, wired in after moot's next release. No other
     tool has one.
  6. Dan 1.x does this with rules and simple techniques, with no validation plumbing. Each team names its
     quick-validation command in its manifest. The Orc runs it before the candidate-to-main push and records the
     result in the push message. Long runs on released code are run by hand. Automatic promotion and real validation
     tooling are Dan 2.x's.
  7. Dan's after-every-landing validation run stops once this is in place.
- **The designer's reading of point 7.** It is read per team: the stage stops for a team once its manifest names
  `validate`, so no team loses its validation run before quick validation is in place for it.
  - That is the only check land needs. It is a stop, not new plumbing.
  - The G9 lines stay for teams without the line, as the Jin 1 lines stay for teams not yet switched (§1
    principle 8).
- **Where the line sits** (the designer, on Coord-land #35660). Bob's example is one bare line, so it is a top-level
  key. `[land] validate` already holds the local validation tier, a table that `alpha_cfg`
  (`lib/dan/landing/validation/tier.py`) reads for install, bisect and migrate; a string there would break them. No
  manifest had a top-level `validate` when this was written, and the manifest reader keeps keys it does not know.

## Not changed here
- **The rule text of rules 11 and 16** lives in the rules file, not this spec. It is Bob's to make, on his "make this
  a rule" and his yes to the exact text:
  - rule 11's line "a test that would need a fake of the zone's own code is not a ZUT" is rewritten to match;
  - rule 11's validation bullet takes the new definition;
  - rule 16 names `ccjin prove --level zut|zit|rit`.
- **The charter's "what it does" 3** still says "The full build and the tests between zones then run once". It
  changes only on Bob's go-ahead.
