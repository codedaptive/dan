# 0215: the hourly sweep leaves hotfix folders alone; a joined folder whose branch is gone is refused as joined

- **Date:** 2026-12-23
- **Status:** accepted. Land's folder-remove-unborn-head carries the code and the rows. The two zone/docs/SPEC.md
  lines below go in with land's own docs pass, because the `--force` sentence exists so far only in zone/land's text
  (doc-pass-1222, 0f1ff442b).
- **Who decided:** the designer, on Coord-land #47255, taking land's picks. The hotfix folder keep is Orc-Dan's
  #46292.

## What changed in the spec

zone/docs/SPEC.md, codeteam-land's hourly steps and folder-remove:

- **sweep_cache_shells** gains: "A folder named `wo/<lane>/hotfix-<name>` with no request record is a lane's hotfix
  folder, kept on purpose (§22). It is left silently, as one an open record names is, and never removed. Any other
  unrecorded leftover is handled as before."
- **folder-remove `--force`** gains: "A record that says the request joined, whose folder's branch is gone (HEAD is
  unborn), is refused under `--force` alone too, exit 1. The line says the request joined and its branch is gone,
  never that its work never joined, and names `--force --drop --reason <why>`."

## Why

- **Hotfix folders.** Since Orc-Dan #46292, a lane's hotfix folder lives at `wo/<lane>/hotfix-<name>`, detached at
  the base with no request record. The idle sweep already skips it. sweep_cache_shells did not, so it printed `kept`
  for every such folder every hour. That line asks for no action, so it is noise that hides real leftovers. One
  rule for both sweeps.
- **The unborn joined folder.** A removal that does not know the folder's tip cannot prove the work is carried, and
  ccwuji refuses that removal anyway. So the refusal stays. Only its words were false: the record says the request
  joined, and a line saying it never joined sends the reader looking for lost work that is on the zone.

## Options not taken

- **Let `--force` remove a joined folder whose branch is gone.** ccwuji refuses it, and the files in such a folder
  are unsaved work by definition. `--force --drop --reason` saves them under `discarded/` first.
- **Keep the hourly `kept` line for hotfix folders.** It repeats a known state every hour and changes nothing.
