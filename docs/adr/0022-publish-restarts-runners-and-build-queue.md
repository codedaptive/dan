# 0022: A v5.5 publish restarts the landing runners and the build queue too

- **Date:** 2026-11-30
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#21704), from land #21702. The rule itself is
  S-53, already in SPEC v5.2:95.
- **What changed in the spec:**
  - SPEC-branch-flow-v5.5 §9 step 8 named only the codeteam2 loops among what a publish restarts. It now also names
    the landing, recheck and validation runners, which get a restart request when the publish changed the landing
    tool, and the build queue, whose restart is requested when it changed the build queue's code. A publish that
    cannot tell what it changed owes every restart that applies.
  - SPEC-branch-flow-v5.1 §9 (the runner row) and SPEC-branch-flow-v5.2 (Stage 3's Who line) named the runner's
    label as `com.bob.codeteam-land.<team>`. They now name it `<prefix>.codeteam-land.<team>`, the prefix as
    SPEC-launchd-labels gives it.
- **Why:**
  - Every landing runner on this Mac was still running code from Nov 25-27, which named the build queue's old label,
    so each publish's build-queue restart failed with exit 113 (land #21702). Only the old git promote asked the
    runners to restart; v5.5's publish never did. S-53 asks for it after every promote, and on v5.5 the publish is
    the promote (§9 step 8).
  - The two label lines would turn false when set `launchd-label-neutral` publishes. Naming the prefix by reference
    keeps them true before and after the switch. They were not marked as dated history, because v5.1 and v5.2 still
    govern the parts v5.5 does not replace.
- **What it replaces:** nothing in S-53. v5.5 now says where S-53 is carried out.
