# Cleaning build output: the tools clean, lanes never do

Designer-CodeteamJJ, 2026-11-28 (Bob, through creator). Disk is the tools' job. This file says when the landing tool
cleans a team's build output, and what removing a request folder takes with it.

## 1. Who cleans
1. The landing tool cleans. A lane, a coordinator or a lead never runs a clean target for disk's sake, with two
   exceptions: the command a refusal under SPEC-branch-flow-v5.5 §28 step 3 names for a dirty folder, and `make
   clean` in a finished folder before that seat disposes of it (Bob, 2026-12-24, via creator #6198 and #6200).
2. **Which clean runs.** The completion clean, at join, landing and retirement, is SPEC-branch-flow-v5.5 §28 steps 1
   and 2 (ADR 2037): `make clean`, which is the repository's own `clean` when it has a root Makefile and Dan's
   `zone-clean` removal otherwise. The idle clean (section 4) and the zone folders' clean (§28 step 5) stay
   `make zone-clean`.

## 2. After each publish
1. A publish cleans nothing (Bob, 2026-12-01, creator hotfix 5). Zone folders keep their build output across a
   publish, so each zone's next build starts warm. The landing tool runs no `make clean` and no `make clean-builds`
   after a publish, in any folder.
2. Every team keeps the idle clean (section 4) on its zone folders and request folders, whether or not its Makefile
   has a `clean` target. A zone folder is also cleaned after each zone integration test run and each combined
   integration test run (SPEC-branch-flow-v5.5 §28 step 5, 2026-12-23).
3. A request folder that joins, lands or is retired is cleaned and removed at once (SPEC-branch-flow-v5.5 §28 step
   2). Sections 3 and 4 still cover open request folders.

## 3. Request folders
1. Every team keeps the idle clean (section 4) on its open request folders, whether or not its Makefile has a
   `clean` target.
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
6. A request folder that is not its own work tree top gets no make run: the idle clean skips it, prints one line
   naming it, and records nothing (land's ff-unique-work-top, Orc #9392; ADR 2046). The refusal record of SPEC v5.5
   §28 step 1 belongs to the clean at a zone landing or a retirement, which removes the folder; an idle folder stays
   open, so there is nothing to record.
