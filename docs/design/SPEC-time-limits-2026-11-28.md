# Time limits: local commands run to the end

Designer-CodeteamJJ, 2026-11-29, from Bob's order of 2026-11-28 (through creator). A reliable command run in the
foreground runs to the end, and its caller waits. This file says which time limits codeteam's tools keep.

## 1. Local commands have no limit
1. jj, git, make, cargo, test runs and folder-widen run to the end with no time limit. So does every other local
   program the tools run, such as ps, launchctl, tmutil and osascript.
2. A time limit is any bound that stops a command, or gives up on it and fails the work, because time has passed:
   a `timeout=` argument, a deadline or seconds constant, or a shell `timeout N`.
3. A test carries no deadline of its own. A test that waits for a process waits for it to end. The exception is the
   four land tests whose deadline is their named failure message; they keep it:
   - `test_land_local_check_no_machine_lock.py:87`;
   - `test_land_v55_slow_publish.py:66`;
   - `test_land_v55_slow_zit.py:71`;
   - `land-team-skills-tracked.py:28` and `:48`.
4. This replaces every time limit an earlier spec sets on these commands, such as `step_timeout_s` and
   `tests_timeout_s` in SPEC-branch-flow-v5.1.

## 2. What keeps a limit
1. A call to a server or across the network that is known to hang keeps its limit, for example ssh to a remote host
   or a socket probe. Each one kept is listed for creator.
   - **Git's remote calls** (fetch, push, ls-remote) keep a deadline: the manifest's `[land] git_remote_timeout_seconds`,
     120 when unset. At the deadline the whole process tree ends, git's helpers such as ssh included, and the call raises
     `GitError` with `timeout` set (ADR 2071).
   - **The Herdr app's command** (`herdr-app do`, through the app port) keeps 15 s: it talks to the running app, which
     can hang. A timeout is a `HerdrAppError`, logged, and never stops a team.
2. Before it restarts a team's loop after a publish, the landing tool waits up to 30 s for that loop's run lock
   (`wait_loop_exit`). When the wait runs out, it skips that loop's restart, so one stuck loop cannot hold up the
   other teams' restarts. The lock is `team/v2/run.lock` under the manifest's `worktree_root` when that key is
   present (including an empty value), otherwise under `~/devlop/team-<manifest stem>`, with `~` expanded. The stem
   is the symlink-resolved manifest's filename without its extension.

## 3. What is not a time limit on a command
1. A stop that acts on a run that is both silent and idle, never on elapsed time alone, as the hang rule of
   SPEC-branch-flow-v5.2 does for tests.
2. A wait that ends only the waiting. The work it waits on goes on, and nothing is failed or cancelled when the wait
   ends. Examples:
   - a bounded wait that hands back a ticket while the job keeps running;
   - a wait for another process to exit before the next step, including the wait between asking a process to stop
     and forcing it.
   - the short drain of a killed process's output pipes after its deadline (at most 2 s), so its last output is read.
     It is part of the caller's deadline, not a limit of its own (Orc #16330).

## 4. Folder-widen
1. Folder-widen runs only when the request folder is missing paths. It never runs on every test call.
   - A test call first compares the folder's widen record with the folder as it is now. The record holds the
     request's own files, the manifest's digest and the working-copy commit, as they were at the last widen. When
     they match, nothing runs.
   - When they differ, the call runs `codeteam-land <manifest> folder-widen <folder> --tree <root> --check`, which
     widens nothing. Exit 0 means nothing is missing, and no widen runs. Exit 1, any other exit, or a check that cannot
     be started all mean the widen runs, so a needed widen is never skipped.
   - The check writes no record. So while the record differs and nothing is missing, every test call runs the check,
     and never the widen.

## 5. Timing verdicts round down to tenths

Before any timing report or any comparison with a timing target, elapsed seconds are rounded down to whole tenths
(Bob, creator #20706, 2026-12-29): 2.009 s counts as 2.0 s and passes a 2.0 s target. Raw measurements are kept
unrounded in diagnostics. The rule applies to timing verdicts only; it adds no tests and holds no release (ADR 2084).
