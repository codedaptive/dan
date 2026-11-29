# Cleaning build output: the tools clean, lanes never do

Designer-CodeteamJJ, 2026-11-28 (Bob, through creator). Disk is the tools' job. This file says when the landing tool
cleans a team's build output, and what removing a request folder takes with it.

## 1. Who cleans
1. The landing tool cleans. A lane, a coordinator or a lead never runs a clean target for disk's sake.

## 2. After each publish
1. After each G8 publish, the landing tool cleans every idle zone folder (`<root>/zwt/<zone>`) of the team that
   published. It cleans only that team's zone folders: a publish never cleans another team's folders, and never
   cleans request folders (section 3 says who cleans those).
2. A zone folder is idle when all of these hold:
   - its zone's ZIT lock is free (taken without waiting);
   - no lead is running for that zone;
   - the zone has no open request folder.
   A lead works inside its own open request folder, so the landing tool reads the last two together from the zone's
   open request folders. A zone folder that is not idle is left until the next publish.
3. An idle zone folder runs the repository's own `make clean` in its own tree. It then runs `make clean-builds` too,
   when the repository's Makefile has that target.
4. Every team keeps the idle clean (section 4) on its zone folders and request folders, whether or not its Makefile
   has a `clean` target.

## 3. Request folders
1. Every team keeps the idle clean (section 4) on its open request folders, whether or not its Makefile has a
   `clean` target. The repository's own `make clean` runs only in zone folders after a publish (section 2).
2. `folder-remove` deletes the whole request folder. That includes its build output and its generated caches, such as
   `.codegraph`.

## 4. The idle clean
1. Each team's landing queue runner runs the idle clean in the hourly part of its maintenance pass, at most once an
   hour, on the runner's own timer. A publish never starts it.
2. A runner cleans only its own team's folders: the request folders its team's records name, and the zone folders
   under its team's `<root>/zwt`.
3. A folder that has gone `[land] idle_hours` (6 by default) with no commit and no edit, and that holds build output,
   gets `make zone-clean` once. A zone folder is cleaned only while its zone's ZIT lock is free; when the lock is held,
   it waits for the runner's next pass.
4. A request folder's idleness is read from jj and git. A record with no workspace, which is a v5.4 tree, is judged
   by git alone. A tree git cannot read is skipped, and the orchestrator is told once.
5. A one-shot `queue-run` (`once`) never runs the idle clean.
