# 0049: Which ccjin level the integration test group runs

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj #23709, from creator #23706 (required, correctness) and
  Orc-Tessera #23626. It takes Orc's pick and settles one case Orc's wording left open: a target with checks at both
  levels. Zonetool builds it.
- **What changed in the spec:** SPEC-tatertot-stage5 §1 gains "The level a test group runs". zone-tool's test group
  `integration` now means:
  - level `zone` where the run's target selects a zone check;
  - level `integration` where the target selects none at `zone`;
  - only the ZITs where the target selects checks at both levels.

  `unit` and `validation` keep their own levels. The gates still name their levels themselves.
- **Why:**
  - zone-tool turned group `integration` into level `zone` alone. Tessera's cross-zone test folders
    (`crates/tessera/tests/<lane>/`, six of them) declare their checks at level `integration`, the RITs. So
    `make zone-test-one DIR=<that folder> GROUP=integration` selected nothing, printed `no tests` and exited 0: a run
    that passed with nothing run.
  - The group `integration` is a folder group older than ccjin, and it held both ZITs and RITs. ccjin splits it into
    two levels. A target whose checks sit at only one of the two should run those checks, not neither.
  - Where a target has both, the ZITs run alone, which is what zone-tool does today. Rule 11 has the landing check run
    the RITs, and rule 13 runs them once for each batch. A lane's test run that also ran them would run RITs for each
    lane by habit.
- **Not chosen:**
  - Running both levels for a target that has both. That would add the RITs to every lane's integration-group run of
    a folder zone whose `jin.toml` declares them.
  - A new group name for RITs. Every caller that names the group would have to change, and none needs to: a target
    with only RITs is told apart by what it selects.
  - Leaving the level to the caller (`ccjin run <id>`, tessera's go-around). That run skips zone-tool's type check
    first, and the make targets would stay wrong for every RIT folder.
