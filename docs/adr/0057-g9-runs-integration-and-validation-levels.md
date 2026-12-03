# 0057: G9 runs the integration and validation levels, and no check at any other level

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj #23956, which brought creator #23909 (b) and land #23955.
  Orc and land asked whether this was a question for Bob. It is not: Bob's own words decide which levels G9 runs. The
  sentence that let G9 run other levels was the designer's (v5.5 §10 step 3, 2026-11-20, restated in
  SPEC-tatertot-stage5 §2), so the designer corrects it.
- **What changed in the spec:**
  - SPEC-tatertot-stage5 §2, G9 "What runs":
    - was `ccjin run --level validation`, plus every check `ccjin proven <origin>` calls unproven or disputed;
    - is now `ccjin run --level integration` and `ccjin run --level validation`. A receipt answers each unchanged
      check, and the rest run, whether fresh, stale, failed or disputed.
    - G9 runs no check at any other level. Unit and zone checks stay with G1 and G4. A level no gate here runs, such
      as `harness`, stays with its own runner.
  - Stage5's opening, its §19 hold-back row and its disputed row now send unit and zone checks to their own gates.
  - SPEC-branch-flow-v5.5 §10 step 3's last sentence now says the same.
- **Why:**
  - **Bob's words already fix G9's levels.**
    - v5.5 §10 step 3, from Bob's #7586: G9 runs "the tests between zones (every RIT) and the validation drive", and "A
      zone's own tests (its ZUTs and ZITs) are not run again here".
    - Rule 11: validation runs "all the RITs again as a safety net", and "A RIT should not have to run ZIT".
    - v5.5 §1 principle 2: "Each kind of test runs at exactly one level".
    - With stage5's level table (unit for ZUTs, zone for ZITs, integration for RITs, validation for the drive), these
      say G9 runs the integration and validation levels.
  - **The old line ran checks Bob put elsewhere.** "Every check `ccjin proven` calls unproven" took in zone and unit
    checks, and checks at levels no gate runs.
    - Tessera's four parity checks are at level `harness` and had no receipt yet. So each validation run started them
      without their `PARITY_*` environment, and they failed with failed receipts (tessera #23901).
    - Creator asked that validate-run start no fresh check and no check at a level it does not run.
  - **Each level keeps a gate.**
    - A zone check that a merge leaves unproven is run again by its zone's G4 after the move onto the new origin
      (v5.5 §6 step 5).
    - A unit check is run by G1 once a request changes what it covers.
    - A check held back with its change is answered by G4 on the squash alone (v5.5 §19 step 4).
- **Not chosen:**
  - **Land's and Orc's proposal:** validation-level checks, plus checks at any level that already hold a stale,
    failed or disputed receipt, with fresh checks left to G4 and G7.
    - It keeps zone and unit checks at G9, which Bob's #7586 takes out.
    - It still runs a `harness` check once that check holds a receipt and goes stale, so tessera would need the
      environment after all.
    - It drops fresh integration checks, which rule 11's "all the RITs again" keeps.
  - **"No fresh check" at G9's own levels.** A fresh validation check has no other gate, and rule 11 runs every RIT
    at G9.
  - **Putting `PARITY_*` into tessera's validation environment.** Under this rule, parity's harness checks do not run
    on the validation host at all.
