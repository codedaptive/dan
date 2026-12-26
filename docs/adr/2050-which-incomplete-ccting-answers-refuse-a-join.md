# 2050: which incomplete ccting answers refuse a join

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, on land's join-rebase-inputs as Orc #10259 brought it (creator #10234), amending land's
  and Orc's pick. The interim on unresolved names is out to Bob as `join-unresolved-interim-2`.

## What changed in the spec

- **SPEC v5.5 §5 step 2, "A pick it cannot make is a hard error"** says how each reason `ccting affected` gives for
  `complete: false` counts:
  - *cut short:* the join asks with no depth cap that cuts the reach short; an answer still cut short refuses, owner
    Ting;
  - *not indexed:* refuses only for a file of Z or R missing from the index, owner Ting;
  - *unresolved:* names from outside the repository never count; an unresolved call into the repository's own code
    refuses. While ccting reports both as one count, the join does not refuse on this reason and records the count, and
    nothing calls the pick complete while that count is above zero (creator #10313).

- **The same bullet's owner for an unresolved call in this repository's code** is creator, not "the lane that declares
  the repository's resolution rules in Ting's project config": no lane here holds such a config (Orc #10311). Ting
  reads its Python import roots from pytest's `pythonpath` in the repository's root config (Orc-Ting #10319), and
  root files are creator's. A call ccting does not follow at all, such as a port bound at program start, goes to Ting.

## Why

- Read literally, the old text refused every join: every answer on this repository carries unresolved standard-library
  names (`sys`, `pathlib`, `typing`), so ccting marks it incomplete.
- A standard-library or installed-package name cannot lead to a test in this repository, so it is not a gap in the
  pick. An unresolved call into the repository's own code, such as `host.<name>`, can hide one, so Bob's rule (no pick
  means no run) still holds for it.
- Cut short is a choice of depth, not a limit of the index. On `lib/dan/landing/folders/join.py` at depth 5 the
  answer was cut short and missed `test_cmd_memory_check_port`, `test_deck_app`, `test_deck_web_live` and
  `test_deck_web_server`; at depth 50 the cut-short reason cleared and all four were found. Accepting a capped answer
  would run fewer tests than the change reaches.
- A file that is not indexed matters when it is one of the changed files, since ccting cannot answer for it at all.

## Options not taken

- **Land's and Orc's pick: refuse only on cut short or not indexed, never on unresolved.** It drops the refusal for
  unresolved calls into the repository's own code, which §5 names, and cut short at depth 5 would still have refused
  this join.
- **Refuse on every unresolved answer until ccting splits the two kinds.** That stops every join on this repository.
  It is the other option put to Bob.
