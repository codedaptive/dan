# 0035: The build queue's plist is generated at install

- **Date:** 2026-12-01
- **Who decided:** Bob, 2026-12-01, through creator #22505 (3): per-machine files, plists included, keep full paths
  built from that machine's home when they are generated. Written into the spec by Designer-CodeteamJJ on
  Orc-Codeteam-jj's request (#22539), from buildq's home-neutral-buildq (buildq #22537).
- **What changed in the spec:**
  - SPEC-launchd-labels §1.3: the build-queue runner's plist is no longer a file in `share/`. `codeteam-buildq
    install` generates it from the machine's home, takes its label from `LABEL_PREFIX`, and installs it in
    `~/Library/LaunchAgents`.
  - §4.4: buildq's `zone/docs/build-queue.md` names that generated plist, not a file in `share/`.
- **Why:** teams are moving to other Macs, one of them with the user `/Users/claude`. `share/codeteam-buildq.plist`
  wrote out `/Users/bob` paths for the program, `PATH`, `HOME` and the log, and launchd does not expand `~`. So the
  plist can only be right for a machine if it is written on that machine.
- **Not changed:** the ssh-agent link's plist (§4.2) holds no home path, so it stays a file in `share/`.
- **What it replaces:** the static `share/codeteam-buildq.plist`.
