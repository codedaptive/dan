# 0239: Three as-built folds: save_push with no checkpoint remote, the optional published zone, the mail home

- **Status:** accepted.
- **Date:** 2026-12-24
- **Who decided:** the designer, stating the code as built, on Orc-Dan #49987 (from runtime #49978) and Coord-shared
  #50004 (shared's findings triage, xvvklnup#261, #263 and #265).

## What changed in the spec

1. **SPEC v5.5 §32 step 7.** A team with `[v2] save_push = true` and no checkpoint remote (`heads_remote = "none"`,
   such as forge) is not switched. The loop sweeps its request branches, the cron branch sweep stays off, and the
   ADR 0195 mirror job runs. `lib/dan/manifest/runtime.py:35` already answers so; the step already said the reader
   needs a checkpoint remote, and this line states what follows from it.
2. **zone/docs/SPEC.md, `move_zones`.** `published` is optional. None or `""` means the landing published no zone,
   and every free zone is a `--move`. A caller whose landing published a zone names it, also when that zone's squash
   is already on origin (land's `owed_published`, Orc-Dan #48932). The old text said a missing one raised
   `ValueError("the published zone is required")`; the code raises nothing (`lib/dan/wujiflow/moves.py:22-60`).
3. **SPEC-mail §1.3, delivery.** Mail for another machine is queued only when the program is an absolute path under
   the sender's home. Any other program is refused with one line, and nothing is queued
   (`lib/dan/team/mail_route.py:126-129`).

## Why

- **No remote means nothing is pushed.** A checkpoint that pushes nowhere cannot stand in for the loop's local
  sweep, so the unswitched path is the right one. Saying it keeps a reader from expecting the cron sweep on forge.
- **A published zone moved as unpublished loses its place.** `_squash_out` answers None both for no squash and for
  a squash origin already holds, so `move_zones` cannot tell a published zone from another on its own. The caller
  knows which zone it published, so the caller names it. Shared's sev 1 (#263) is a code fix-forward to the same
  rule, not a spec change.
- **The other machine runs the tool from its home.** The queued entry names the program relative to the home, so a
  program outside it cannot run there. Refusing at queue time is the only place the sender can still be told.
