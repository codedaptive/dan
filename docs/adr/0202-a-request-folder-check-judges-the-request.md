# 0202: in a request folder, the type-check judges the request, not the DIR

- **Date:** 2026-12-23
- **Status:** accepted
- **Who decided:**
  - Orc-Dan ordered the change (#46084);
  - Coord-zonetool built it (order check-key-per-request) and asked for these lines (#46142), at Kong's request;
  - creator set the no-silent-pass condition (#46148);
  - the designer wrote the spec lines.

## What changed in the spec

`zone/docs/SPEC.md`, zone-check, gains "In a request folder". With `ZONE_CHECK_CMD` set and no `TARGET`:
- **A clean HEAD.** The command gets the request's committed changed files from its base as its paths, plus
  `--wo <request>`, and land's `tool-check` checks them. With no committed change, it gets `--wo` alone, and
  `tool-check` passes with no `cctao` run.
- **Uncommitted edits.** It gets DIR's paths plus `--wo`.
- **The kept result.** One result serves the whole folder whatever the DIR, and is reused while HEAD is clean and
  unchanged.
- **No silent pass.** A syntax error in a changed file fails the check, whatever the team's command.

Outside request folders, `make check` and a cross check are unchanged.

## Why

- **The cost.** A lead that proves 34 files ran 34 type-checks: one per DIR, each a Tao run. They were all on the same
  unchanged commit. With Tao checks starving Zeta (creator #45764, ADR 0201), that was the largest single waste.
- **The answer is the same.** Before tests run, the question is whether the request's code passes the check. The
  request's committed changed files are that code. Checking them once answers every DIR on that commit (charter, always
  true 7; rule 10). It is also stricter than DIR's paths alone, because it covers every file the request changed.
- **Uncommitted edits still run the check.** Kong found that an edit not yet committed would otherwise be answered
  from the committed tree. So a dirty HEAD keeps DIR's paths, and its result is never reused.

## Every program in the command sees the real files (creator #46148)

- **The first draft gave the command only `--wo <request>`.** aimodel's command is
  `py-syntax-check "$@" && … tool-check`. There `py-syntax-check` would have taken `--wo` and the request name as paths,
  matched nothing, and passed.
- **aimodel's Tao rules have no `python-syntax` rule.** Creator checked this on Omega with cctao 1.1.2. So that pass
  would have been silent lost coverage, and aimodel keeps `py-syntax-check`.
- **So the command gets the changed files as paths, plus `--wo`.** Every program checks the same real files. The list
  is the same for every DIR on the commit, so the one kept result stands.
- **A regression test** shows a syntax error in a changed file failing the check with `--wo`, under a compound command.

## Options not taken

- **Keeping one check per DIR.** It repeats the same answer on the same commit.
- **Sending DIR's paths and `--wo` always.** That keeps the cache split per DIR, which is the cost itself.
- **Leaving compound commands out of the reuse** (creator's other option). It keeps aimodel's cost, and the
  changed-file list gives the same coverage.

## As built (Coord-zonetool #46254, saved 1adb8b461)

- **The request's base is the zone guard's:** the merge-base with `zone/<lane>`, raised to the Wuji record's `base`.
  The changed-file list and the guard's changed paths therefore come from one base.
- **The kept row also holds the base and `cctao --version`.** It is reused only when the tree, command, checker, clean
  HEAD, base and version all match. A new Tao, or a zone move that changes the base, runs the check again.
- **A base or version that cannot be read** falls back to DIR's paths plus `--wo`, and that result is never reused.
  An unknown input never gives a reused pass.
