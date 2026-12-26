# 0269: Program-running git keys are refused on read-only seats and lanes

- **Status:** accepted. Hooks builds it as ff-wlq-program-keys.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed guard-program-keys (6d44d018, #55017), taking the
  pick of hooks and Orc, option (a), from Kong's sev 1 wlqrnwxs#7 (also solmypzs#83).

## What changed in the spec

1. **Zone guard SPEC, "Git, patch input and seats".** A git command that sets a key making git run a program is
   refused on a read-only seat (`spec-guard`, `docs`, `docs-review`) and on a zoned or walled lane, as it already is
   on the upstream-PR route. The keys are the one list in `program_keys.py`, among them `core.pager`, `pager.*`,
   `man.*` and `help.browser`, set with `-c` or `--config-env` on the line or in an expanded alias.
2. **Zone guard SPEC, "Limits".** The limit now covers only the other seats.

## Why

- **The control already exists, and the case recurred.** `program_keys.py` already refuses these keys on the
  upstream-PR route (solmypzs#83). Kong found the same path open again on read-only seats and lanes (wlqrnwxs#7).
  Creator #50151 adds no new control before a case recurs, and this one has. Reading the same list on more seats
  adds no second list (house rule 1).
- **It is a path to running any command.** `git -c core.pager=<program> log` runs the program, so a read-only seat
  or a lane could write anywhere. That outweighs the cost: no seat needs to set a pager or viewer on a git line.
- **It is unlike wlqrnwxs#6.** There the arguments came from a runner's stdin, which the guard cannot read, so a
  check would need new parsing. Here the keys are on the line, where the guard already reads them.

## Options not taken

- **(b) Keep the documented limit and close #7 at sev 3, as #6 was.** That leaves a read-only seat able to run any
  program through a key the guard already knows and refuses elsewhere.

## Amendment 1 (2026-12-25): the environment pairs, and the list's file

- **Who decided:** the designer, on Orc-Dan's decision needed git-config-env-pairs (4ce2b5e9, #55496), from both
  reviewers via hooks #55490, taking Orc's pick (a).
- **What changed (zone guard SPEC).** A program key set for the command by `GIT_CONFIG_COUNT` with a
  `GIT_CONFIG_KEY_<n>` and `GIT_CONFIG_VALUE_<n>` pair is refused the same way as one set with `-c`. The list now
  lives in `program_key.py` (`PROGRAM_KEYS`, read through `is_program_key` in `is_program_key.py`), as hooks built it.
- **Why.** The pairs are git's third way to set a config key on the line, next to `-c` and `--config-env`, and they
  reach the same keys. Naming two of the three ways left `GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager
  GIT_CONFIG_VALUE_0=<program> git log` open on Kong, the hole this ADR closed. The list is the same list, so this
  adds no new control.
