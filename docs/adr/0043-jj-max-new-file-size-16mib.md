# 0043: jj snapshots new files up to 16 MiB

- **Date:** 2026-12-02
- **Who decided:** creator #23347 (a required throughput fast pass), on Orc-Moot #23280. The jj config is team setup,
  which is creator's. Written into the spec by Designer-CodeteamJJ.
- **What changed in the spec:** SPEC-branch-flow-v5.5 §11. In the team jj config's `[snapshot]` table,
  `max-new-file-size` changes from `"1MiB"` (jj's default, kept) to `"16MiB"`.
- **Why:** at jj's 1 MiB default, a ccjin receipt over 1 MiB (1.3 MiB seen) cannot be snapshotted, so every
  FactExtractionKit join on team moot was refused. One join also swept a receipt deletion into the lane's commit
  (#51586), and Orc-Moot cleared each case by hand. Creator raised the limit by editing team-moot's
  `land/jj-config.toml` (#51367), but the tool rewrites that file before every jj call, so the edit was lost at once.
  The value therefore goes in the config text the tool writes, for every team.
- **Not chosen:** keeping receipts out of request folders, the other option Orc-Moot named. That is a change to
  where ccjin writes, outside this config.
