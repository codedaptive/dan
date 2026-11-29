# Cleaning build output: the tools clean, lanes never do

Designer-CodeteamJJ, 2026-11-28 (Bob, through creator). Disk is the tools' job. This file says when the landing tool
cleans a team's build output, and what removing a request folder takes with it.

## 1. Who cleans
1. The landing tool cleans. A lane, a coordinator or a lead never runs a clean target for disk's sake.

## 2. After each publish
1. After each G8 publish, the landing tool cleans every idle zone folder (`<root>/zwt/<zone>`) of the team that
   published.
2. A zone folder is idle when all of these hold:
   - its zone's ZIT lock is free (taken without waiting);
   - no lead is running for that zone;
   - the zone has no open request folder.
   A zone folder that is not idle is left until the next publish.
3. An idle zone folder runs the repository's own `make clean` in its own tree. It then runs `make clean-builds` too,
   when the repository's Makefile has that target.
4. A team whose Makefile has no `clean` target keeps the idle clean: `make zone-clean` in a zone folder or request
   folder once it has gone `[land] idle_hours` (6 by default) with no commit and no edit.

## 3. Request folders
1. Every team keeps the idle clean on its open request folders, whether or not its Makefile has a `clean` target. A
   request folder idle past `[land] idle_hours` gets `make zone-clean` once. The repository's own `make clean` runs
   only in zone folders after a publish (section 2).
2. `folder-remove` deletes the whole request folder. That includes its build output and its generated caches, such as
   `.codegraph`.
