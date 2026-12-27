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
- **Later the same day** (Kong via shared #21845, Orc-Codeteam-jj #21848):
  - SPEC-launchd-labels §1.2 said the old prefix is read only for the move. It also names the readers' match under
    both prefixes (§2), until §5 drops it.
  - §3.2 said a failed bootout means the old job was not loaded. Shared's helper checks that once with
    `launchctl print`, and an install whose old job is still loaded installs nothing (land's `cmd_service`), which
    keeps §3.1's promise of no two copies. The spec now says so, and that the herdr server's old job follows item 6
    of SPEC-gortex-additions, which prints before the bootout.
- **Also later** (Orc-Codeteam-jj #22077, on Kong's reading of the word "instead"): §3.2 said the herdr server's
  old job follows item 6 "instead", which can be read as exempting it from the check after a failed bootout. That
  was not meant. The print before the bootout (item 6) covers a job with a process. The check after a failed bootout
  covers a job that is still loaded, and §3.2 gives it for the same reason it gives it for every other job: no team
  runs two copies. §3.2 now says the herdr server's old job takes both. Loop's `_retire_old_job` already does.
- **What it replaces:** nothing in behaviour. Both lines described what loop's member did at the time.
- **Later implementation:** squash `nyxswwptrwrmkzqwyuvnpykuxpntzllm` deleted the unused `herdr_ensure_server.py`, including `_retire_old_job`, along with the old `Herdr` client.
