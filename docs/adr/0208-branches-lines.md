# 0208: release lines in the manifest, `[branches] lines`

- **Date:** 2026-12-23
- **Status:** accepted. Shared's reader is built (f23bfcb58 and 474748c76 on zone/shared) and landed in shared's
  squash `xvvklnuprvptyoyyrrmsoomqmtzuuszk`. Land's multi-base landing and line switch build on it.
- **Who decided:** Bob set the branch standard (2026-12-22, via creator #41979). The designer settled its manifest
  form for shared (#41994) and land (#42019). Kong's check on shared's reader (severity 2, `branch_lines.py:32`)
  found it missing from the spec, and the designer wrote it.

## What changed in the spec

SPEC v5.5 §25 step 2 gains "Release lines: `[branches] lines`":
- the inline-array form;
- `develop` required and unique, `candidate` optional, and no `main` in a line;
- at most two lines with a candidate;
- `lines[0]` as main's line, with `base` and the flat keys equal to it or absent, and a mismatch refused;
- the one-line reading with no `lines`;
- each line's zone branches: `zone/<zone>` for the existing line, `zone/<line>/<zone>` for a later one, named once
  and never renamed;
- G8 per line, with only main's line moving the live checkout on a team that follows its base.

## Why

- **One record.** Without `lines[0]` being the record, `base`, the flat keys and the first line could each name a
  different branch. The equality rule lets the existing keys stay, since every gate reads `base`, without their ever
  disagreeing.
- **`main` stays flat.** A team publishes one `main`, the branch other people use (charter). A line names only its
  own develop and candidate.
- **Zone branch names never change.** A rename at a line switch would move every open request folder's base. Naming
  a line's zone branches once, and reading them from the line, means the switch renames nothing. `@` is avoided
  because jj reads `name@x` as a remote bookmark.
- **The rest of the standard** stays in task: the line switch, the freeze of a prior line, a fix to a prior line by
  hotfix with Bob's yes, a Wuji store per line, and the version rule text. The version rule text goes to Bob before
  any edit. Each follows in the spec when it is built.

## Options not taken

- **A line holding its own `main`.** That would allow two `main` branches per team.
- **Reading the zone branch from the line's position.** The first line would then change its zone branches whenever
  a new line was put first.
