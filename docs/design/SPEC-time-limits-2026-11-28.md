# Time limits: local commands run to the end

Designer-CodeteamJJ, 2026-11-29, from Bob's order of 2026-11-28 (through creator). A reliable command run in the
foreground runs to the end, and its caller waits. This file says which time limits codeteam's tools keep.

## 1. Local commands have no limit
1. jj, git, make, cargo, test runs and folder-widen run to the end with no time limit. So does every other local
   program the tools run, such as ps, launchctl, tmutil and osascript.
2. A time limit is any bound that stops a command, or gives up on it and fails the work, because time has passed:
   a `timeout=` argument, a deadline or seconds constant, or a shell `timeout N`.
3. A test carries no deadline of its own. A test that waits for a process waits for it to end.
4. This replaces every time limit an earlier spec sets on these commands, such as `step_timeout_s` and
   `tests_timeout_s` in SPEC-branch-flow-v5.1.

## 2. What keeps a limit
1. A call to a server or across the network that is known to hang keeps its limit, for example ssh to a remote host
   or a socket probe. Each one kept is listed for creator.

## 3. What is not a time limit on a command
1. A stop that acts on a run that is both silent and idle, never on elapsed time alone, as the hang rule of
   SPEC-branch-flow-v5.2 does for tests.
2. A wait that ends only the waiting. The work it waits on goes on, and nothing is failed or cancelled when the wait
   ends. Examples:
   - a bounded wait that hands back a ticket while the job keeps running;
   - a wait for another process to exit before the next step, including the wait between asking a process to stop
     and forcing it.

## 4. Folder-widen
1. Folder-widen runs only when the request folder is missing paths. It never runs on every test call.
