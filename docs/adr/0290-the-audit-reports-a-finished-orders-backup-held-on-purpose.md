# 0290: the audit reports a finished order's backup held on purpose

- **Status:** built by shared (BranchLeftovers.held, 209122882); runtime confirmed (#63573), loop ordered. This
  records it.
- **Date:** 2026-12-28
- **Who decided:** creator (#62972, backup-refs-held), via Orc-Dan #62981, #63568 and the correction #63576.

## What changed in the spec (SPEC v5.5 §3, The audit)

- A finished order's `refs/backup/wo/<order>` is kept on the backup mirror as a recovery copy and reported once as
  `HELD ON PURPOSE`, never as a leftover. A live order's backup is not listed.
- **Correction (2026-12-28, Orc-Dan #63576):** the first text had it backwards (live orders held, finished ones
  going); the code holds finished orders' backups and leaves live ones unlisted.

## Why

- A finished order's backup is the recovery copy of published work; listing it as a leftover invited a sweep that
  loses it (rule 1, never lose work). Saying once that it is held on purpose answers the reader without a standing
  line.

## Options not taken

- **Hide held backups from the audit:** the reader could not tell held from missing.
