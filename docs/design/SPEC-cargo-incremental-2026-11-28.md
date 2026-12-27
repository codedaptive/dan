# Incremental Rust builds: on only in zone folders

Designer-CodeteamJJ, 2026-11-28 (Bob, through creator). This file says when a Rust build runs with incremental
compilation, for every team whose manifest sets `CARGO_INCREMENTAL` in its `[env]`.

## 1. Which builds run with it
1. A build that a session runs in its zone folder (`<root>/zwt/<zone>`) takes the manifest's `CARGO_INCREMENTAL`
   value.
2. A build in a request folder (`<root>/wo/...`) runs with `CARGO_INCREMENTAL=0`, whatever the manifest says. This
   covers builds a session runs there and jobs the build queue runs for that folder.
3. Every build of a landing, run or queued by the landing tool, also runs with `CARGO_INCREMENTAL=0`, whatever the
   manifest says and whatever folder it runs in. A landing command typed at a shell outside a landing, such as
   `combined-tests-check`, is not a build of a landing. This covers:
   - G4, including its run in a zone folder;
   - G7 and every build in `jj-integration`;
   - validation runs and rechecks.
4. A landing build no longer takes the manifest's value for this key. This file changes no other `[env]` key.

## 2. Clearing the old caches
1. Once, when this change publishes, the `incremental/` folders under the build output of `jj-integration` and of
   every open request folder are removed, for every Rust team. They are cache only: cargo rebuilds what it needs.
2. The clear removes nothing else. Zone folders keep their `incremental/` folders, since their builds still use them.
3. The clear reports the bytes it freed.
