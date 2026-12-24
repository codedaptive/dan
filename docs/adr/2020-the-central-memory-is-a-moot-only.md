# 2020: the central memory is a MOOT only

- **Status:** accepted. Shared's machine.toml central reader and central memory store, and hooks' zone guard, build to
  it.
- **Date:** 2026-12-23
- **Who decided:** Bob, relayed by creator #4315 and #4316: "Bob specified central Moot plus per-repo Moot. ... Do
  not bind central to repo 4242 or substitute a files-only central deployment." Orc-Dan2x #4320 asked for the spec
  to follow. This replaces the files central that ADR 2015 designed.

## What changed in the spec

SPEC-dan-2x-herdr-core §10.8:
- **§10.8 and §10.8.1.** The central scope is a MOOT only. It has no files store and no central folder. The
  repository scope keeps both stores, MOOT and files, with one contract suite.
- **§10.8.6.** `machine.toml`'s `[memory.central]` holds `backend = "moot"` and `url`. Any other backend, or a
  `folder` key, is refused. The central folder's HOME rule is gone with the folder.
- **§10.8.3 and §10.8.5.** The zone guard has no central folder to guard. The isolation tests run the two scopes on
  two scratch MOOT servers, one each, with the files store standing in for `repo` only. Test 11 refuses a central
  that is not a MOOT.
- **§10.8.4.** The central store is a different MOOT from every team's `repo_url`, as before.

## Why

- **It is what Bob asked for.** §10.8 already opened with Bob's confirmation of one central system MOOT plus one per
  repository (creator #3033, #3147). Yet the design also offered a files central, which a machine could have been set
  up with instead. Bob has now ruled that out.
- **One shape for a shared store.** Every team reads and writes the central store. With only one backend, no machine
  can split it into a folder that other machines' MOOT never sees.

## Option not taken

- **Keep the files central in code but not deploy it.** It would leave a backend nobody may use, plus its HOME rule
  and its folder guard, as dead code to test and maintain.
