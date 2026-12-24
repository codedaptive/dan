# 0182: clean before new work, and three landing readings

- **Status:** accepted.
  - The clean gate is ordered as set clean-gate (Orc-Dan #43353): shared's dirty-folders check, zonetool's
    `make zone-clean`, land's clean-and-remove and refusals, hooks' lead-start refusal, and loop's patrol.
  - Land's refusal of an unnamed hand merge is built (3fcbd9146).
  - The orphan removal is built (b6430b87b) and joins after land's squash.
  - The second G7 pass and `reach-answer` are land's to build.
- **Date:** 2026-12-23
- **Who decided:** Bob, for the clean gate (creator #43321). The designer (Designer-Dan) made the readings, answering
  Orc-Dan #43340, #43358, #43396 and #43426.

## What changed in the spec

1. **SPEC v5.5 §29, "Clean before new work",** is new and quotes Bob's order:
   - the clean command is `make zone-clean`;
   - join, landing and retirement clean the folder, then remove it;
   - `wo-cut`, the landing and a lead's start refuse while an earlier folder is dirty;
   - the one override is a `kept:` line in a ledger;
   - zone folders clean after each ZIT run and each G7;
   - patrol reports disk use and the kept lines each day.
2. **SPEC v5.5 §8 step 2, the unplaced reach (ADR 0181):** Orc answers with
   `codeteam-land <manifest> reach-answer <batch> <kit>...` or `none --reason`. A second, short G7 pass runs the
   named kits, and G8 refuses the batch until that pass has run and passed.
3. **zone/docs/SPEC.md, the partner rule:** on a v5.5 team, a member's own `--no-ff` merge of a partner that nothing
   names is not a partner merge, and tool-check refuses it.
4. **zone/docs/SPEC.md, `folder-remove`:** an orphan, whose git dir is gone, has no guard file left to read. So the
   hold finds no findings and the removal does not die. It is removed only when every commit is carried and nothing
   is unsaved. Unsaved files are refused, `--force` and `--drop` change nothing, and Orc-Dan gets one NOTE.

## Why

- **The clean command.** Bob wrote "make clean". Dan's own target for this is `make zone-clean`, which reaches every
  worktree of every team through `MAKEFILES`. Dan's repository has no root Makefile. An alias named `clean` would clash
  with a repository's own `clean` target. So the spec names the command that works everywhere, as the one Bob means.
- **The kept line.** Bob asked for "an explicit 'kept on purpose' ledger line". The line goes in the ledger of the
  seat that keeps the folder, and carries a date, so patrol's daily list shows how long each keep has lasted.
- **The unplaced reach.** G7 plans its steps before Orc can answer. A short second pass on the same tree tests the
  named kits without planning G7 again. G8 already refuses a batch with no evidence, so it refuses until that pass
  has run. A verb gives Orc's answer one way into the record, rather than an edited file.
- **The hand merge.** The `--no-ff` line describes how the wall check charges a member's own commits. It does not
  license a merge. On a v5.5 team every partner merge comes from a named set or a `--with` cut (§17 step 2, ADR
  0176). A merge that nothing names brings another zone's code in without a set, which is what the walls refuse. Not
  a Bob question: the spec settles it.
- **The orphan.** The spec's rule that a removal "dies when the guard file cannot be read" guards against hiding a
  finding in a damaged file. An orphan's guard file is not damaged: it is gone, along with its git dir. Refusing
  for ever would keep a dead folder for ever and protect nothing. Rule 1 (never lose work) is kept, because every
  commit must be carried and unsaved files block the removal. Not a Bob question: the spec's own rules settle it.
