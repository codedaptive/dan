# 0046: A publish that changes a team's manifest restarts that team's runners

- **Date:** 2026-12-02
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#23551), from land #23549. Land and Orc both
  picked this answer.
- **What changed in the spec:** SPEC-branch-flow-v5.5 §9 step 8. A landing, recheck or validation runner whose own
  manifest the publish changed (its team's `teams/<team>.toml` in the live checkout) now gets a restart request even
  when the landing tool did not change. Before, only a change to the landing tool's code earned one.
- **Why:**
  - A runner builds its team from its manifest when it starts and keeps it until it restarts. The ccjin switch
    (d28d248a) changed only `teams/codeteam-jj.toml`, so no runner restarted, and codeteam-jj's validation runner
    kept running its team from before the switch, on the old path (land #23549).
  - The rule in product.md says `teams/*.toml` are the live manifests and a change to one is a change to that team.
    A runner that keeps the old manifest breaks that rule until something else restarts it.
  - SPEC v5.2's restart rule (S-53) restarts what runs the code a promote changed. A runner's manifest is part of
    what that runner runs, so this follows the same intent.
- **Not chosen:**
  - Restarting every runner on any manifest change. Only a runner whose own manifest changed is running anything
    stale.
  - Having a runner re-read its manifest before each job. That would change how the runner is built, which is the
    land lane's call; the restart request already exists and each runner already restarts between jobs.
