# 0186: A tracked build-named folder is source, and shared alone moves the hosts file

- **Status:** accepted. Zonetool's zone-clean already keeps such a folder. Shared's dirty-folders check moves onto
  the same predicate. Runtime's hosts-move-writer only switches its writers to `dan.paths.mail_hosts`, and its
  one-time move is dropped.
- **Date:** 2026-12-23
- **Who decided:** the designer (Designer-Dan, answering Orc-Dan #43871 items 2 and 3, from zonetool #43662 and Kong
  via shared #43672). It reads ADR 0182 (§29) and ADR 0177 (Dan's state off the top of `~/devlop`). Neither changes
  Bob's order.

## What changed in the spec

1. **SPEC v5.5 §29 step 1.** A folder with a build-output name that holds a git-tracked file is source. `make
   zone-clean` keeps it, and step 3's dirty-folders check does not list it. Both read one predicate, kept once in
   shared beside the list of names.
2. **zone/docs/SPEC.md, `codeteam-check-team`'s `~/devlop` row.** `.codeteam-hosts.json` is moved by shared, whose
   `load_hosts` already adopts the old file into `dan.paths.mail_hosts`. `team-links` stays runtime's.

## Why

- **The gate could never clear.** zone-clean keeps a tracked build-named folder, because removing tracked files
  would lose work (rule 1). The check listed that folder for its name alone. So the gate would refuse new work for a
  folder no clean would ever remove. Two seats judging "build output" two ways is a duplicate (house design rule 1),
  so one predicate serves both.
- **One mover.** Two programs moving the same file race and can leave two copies. Shared's reader already adopts the
  old file on first read, so it is the lowest place that covers every caller, and runtime's one-time move adds a
  second writer for no gain.
