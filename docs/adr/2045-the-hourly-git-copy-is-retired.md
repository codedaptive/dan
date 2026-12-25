# 2045: the hourly git copy is retired

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** Bob retired the hourly git backups (creator #8969). The designer wrote it into the spec for set
  retire-git-backups (shared, loop, runtime), on Kong's severity 1 finding (Coord-shared #9161, Orc) and Designer
  #9020.

## What changed in the spec

- **SPEC v5.5 §25 step 3** no longer describes the mirror. There is no hourly copy to `refs/backup/*`, and
  `mirror_remote`, `mirror_min`, `backup` and `backup_min` are read no more. The hourly sweep of landed branches stays,
  pushes nothing, and never deletes §30's refs. The audit checks the zone's GitHub copy against §30's refs.
  `codeteam backup` and teardown's backup warning are gone.
- **The off switch for `origin`** (Coord-runtime #9169). The sweep's deletions on GitHub used to stop under
  `local_only = true` or `mirror_remote = ""`. With `mirror_remote` read no more, `local_only` is the one switch. Forge,
  the one team that sets `mirror_remote = ""` (no pushes to its origin until Bob says), gets `local_only = true` from
  creator when it moves to this code.
- **Stray zone copies** (Kong's question 7, Coord-runtime #9169). The audit does not use `origin refs/heads/zone/*` as
  a zone's copy, but it still lists a `zone/<name>` there for a zone that is neither a lane nor orc under "on GitHub,
  not allowed": Bob's rule (2026-10-23) allows no leftover branch on GitHub, and the check costs one `ls-remote` the
  audit already makes.
- **§25 step 1:** the installer record has no `[mirror]` table. **§25 preamble:** names the retirement.
- **ADR 0131** step 3 is marked superseded by this ADR.

## Why

- §30 already puts each zone's tested commit on GitHub, read back exactly, and checkpoints a request's unique work
  before its folder goes. A forced hourly copy of untested tips beside that is a second, weaker record that nobody
  restores from.
- The forced push also made the audit report a "behind" copy after every landing, which is noise.

## Options not taken

- **Keep the mirror off by default** with `mirror_remote = ""`. Code that no team runs is dead code, and it goes.
