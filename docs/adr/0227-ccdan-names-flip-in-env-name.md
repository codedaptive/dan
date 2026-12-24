# 0227: The ccdan names flip in env_name alone

- **Status:** accepted. Shared's identity `env_name` is joined on zone/shared at 9ac7583d8 (env-name-identity). The
  moves of written-out names and the flip itself are not yet built.
- **Date:** 2026-12-24
- **Who decided:** the designer, recording Orc-Dan's pick b (#48426, after loop #48421 and #48425), from
  shared's DONE #48503 and Kong's sev 1 that no ADR or §30 line covered the identity.

## What changed in the spec

SPEC v5.5 §30 step 7, "The cutover", replaces "each member flips its own readers in its own member of the set" with
two steps and a condition:
1. **The set lands with no name changed.** Each member routes its readers and writers through `env_name`, which
   returns the `CODETEAM_<KEY>` it is given unchanged and refuses an empty key. `env_prefix` already names `CCDAN_`.
2. **The flip is one later change, in `env_name` alone.** It maps `CODETEAM_<KEY>` to `CCDAN_<KEY>`. It ships in the
   version each team is woken on at its switch.
3. **The condition.** The flip is cut only when no program writes a `CODETEAM_` name out. Every written-out name,
   shared's own included, moves to `env_name` first, in conversion orders. A test sets or reads a key through
   `env_name`, so the flip changes only shared's names table. `OLD_STORED` stays.

Steps 3 and 5 are unchanged: the end state is `CCDAN_<KEY>`, read through `env_name`, and no old name is read.

## Why

- **The same-set flip broke the batch.** Shared went back to the develop-1.x names in squash-callers-compat
  (c05fbcf15), while its `env_name` still mapped `CODETEAM_` to `CCDAN_`. Every name buildq read through `env_name`
  was then never set, and its zone integration run failed 39 tests from that one mismatch (Coord-buildq, job
  20261224-020721-f021db). A reader flipped before its writer reads nothing, the risk ADR 0187 named. Code
  written by seven lanes cannot be made to flip in one commit across a batch of squashes.
- **One function makes the flip atomic.** When every name comes from `env_name`, the flip is one line in one file,
  and no reader can be ahead of its writer. Until then the identity makes every move to `env_name` free of behaviour,
  so a move waits on nothing and blocks nothing.
- **Bob's ruling holds.** Bob, via creator #42088: no compatibility links, and no old environment name is read. The
  identity reads exactly one name for each key at any time: the `CODETEAM_` name before the flip, and the `CCDAN_`
  name after it. Nothing reads both.
- **Why the flip waits for the written-out names.** After the flip, a name still written out would read a
  `CODETEAM_` key that no writer sets any more: a silent miss, and an old name read. So the condition is part of the
  flip, not a later clean-up. It also covers what Kong named: shared's own written-out `CODETEAM_` literals.
- **Rejected: each lane writes the develop-1.x literal until the cutover, then all flip together.** That is the
  plan that just failed. It needs every lane to change in one commit, and it leaves step 3's "never written out"
  broken in the meantime.
