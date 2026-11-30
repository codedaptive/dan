# 0019: Retiring an old-label job: its plist folder and the owner check

- **Date:** 2026-11-30
- **Who decided:** Designer-CodeteamJJ, on Orc-Codeteam-jj's request (#21665). The request came from loop's member
  of set `launchd-label-neutral` (#21664).
- **What changed in the spec:**
  - SPEC-launchd-labels §3.1 said an old `com.bob.` job's plist is removed from `~/Library/LaunchAgents`. It now names
    the folder by job: `~/.local/state/codeteam2/launchd` for the herdr server, and `~/Library/LaunchAgents` for
    every other job.
  - SPEC-gortex-additions §3, herdr item 6, now covers the session's old-label herdr job too. A PID there means
    `unknown owner: <pid>`. The job is not booted out, its plist stays, and the server is not started.
- **Why:**
  - The herdr server's plists are not in `~/Library/LaunchAgents`. `ensure_server` writes them to
    `~/.local/state/codeteam2/launchd` so that they do not load at login, and loop's member removes the old one
    there. The spec named only one folder.
  - Booting out the old job stops a process just as booting out the new one does. Item 6's rule against stopping a
    process with an unknown owner applies the same way to both. Loop built it so; the spec did not say it.
- **What it replaces:** nothing in behaviour. Both lines now describe what loop's member does.
