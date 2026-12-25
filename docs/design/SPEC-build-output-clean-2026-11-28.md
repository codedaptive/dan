# Cleaning build output: the tools clean, and a lane cleans only its own finished folder

Designer-CodeteamJJ, 2026-11-28 (Bob, through creator). Disk is the tools' job. This file says when the landing tool
cleans a team's build output, and what removing a request folder takes with it.

Bob's later order, SPEC v5.5 §29 "Clean before new work" (2026-12-23, creator #43321), adds cleans and a gate. This
file agrees with it, and §29 governs anything this file does not say (ADR 0198).

## 1. Who cleans
1. Dan's tools clean, at these points and no others:
   - **the landing tool, when a request joins, its change lands or its work order is retired.** It runs
     `make zone-clean` in the request's folder and its agent copies, then removes the folder (§29 step 2);
   - **the landing tool, after each zone integration test run (ZIT) and each combined integration test run.** It
     runs `make zone-clean` in the zone folders (§29 step 5);
   - **the queue runner's idle clean** (section 4).
2. A lane, a coordinator or a lead never runs a clean target for disk's sake. There are two exceptions:
   - **§29's gate (step 3).** When it refuses a cut, a landing or a lead's start because an earlier request's folder
     is dirty, the seat it refused does one of two things:
     - runs the `make zone-clean` command the refusal prints;
     - writes a kept-on-purpose line (§29 step 4).
   - **The completion clean** (Bob, 2026-12-24, creator general.log:30947 and :30950; §29 step 1; ADR 0260). In its
     own finished folder, before the folder is removed, a lane runs `make clean` and then, separately, `make
     tingclean`, until land's completion step runs them. The zone guard allows a lane `clean`, `zone-clean` and
     `tingclean` only in its own worktrees; a make that reaches another folder is refused as before.

## 2. After each publish
1. A publish cleans nothing (Bob, 2026-12-01, creator hotfix 5). The landing tool runs no `make clean` and no
   `make clean-builds` after a publish, in any folder. A zone folder's build output is cleaned at the points in
   section 1, never by the publish.
2. Every team keeps the idle clean (section 4) on its zone folders and request folders, whether or not its Makefile
   has a `clean` target. It catches a folder that no step in section 1 has cleaned.

## 3. Request folders
1. Every team keeps the idle clean (section 4) on its open request folders, whether or not its Makefile has a
   `clean` target.
2. `folder-remove` deletes the whole request folder. That includes its build output and its generated caches, such as
   `.codegraph`.
3. A request folder that has joined, landed or been retired is cleaned and removed at that step (section 1). One
   still on disk afterwards holds §29's gate until it is cleaned or kept on purpose.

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
