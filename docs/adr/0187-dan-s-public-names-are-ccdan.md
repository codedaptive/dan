# 0187: Dan's public names are ccdan

- **Status:** accepted. The set `ccdan-names` is building it. Land writes the new environment names, `made_by`,
  trailers, git identity and sender. Runtime-4 reads and writes `CCDAN_SESSION`, `CCDAN_ZONE`, `CCDAN_HOME`,
  `CCDAN_WARM`, `CCDAN_RIT_SELECTOR` and `CCDAN_MAIL_FORWARDED`. Shared's `dan.paths` holds `program_name`,
  `env_name`, `checkout_path`, `NEW_STORED` and `OLD_STORED` (642e6c434). The other members flip their readers in the
  set. Item 7 is amended by ADR 0227: the set lands with no name changed, and the flip is one later change in
  `env_name`.
- **Date:** 2026-12-23
- **Who decided:** Bob, on 2026-12-22, for the rename itself and for "no compatibility links, no old env names read"
  (creator #42073, #42074 and #42088). The designer made the readings, answering Orc-Dan #42129, #42828 and #43896,
  from runtime #43710 and Kong's sev 1 that no ADR covered the environment rename.

## What changed in the spec

SPEC v5.5 gains §30, "Dan's public names: ccdan":
1. **Programs.** `codeteam` becomes `ccdan`, `codeteam-land` becomes `ccdan land`, `codeteam2` becomes `ccdan loop`,
   and each `codeteam-<x>` becomes `ccdan <x>`. A name without `codeteam` stays. `ccdan up` is the loop's up, and
   `ccdan promote` is §12 step 1's. `publish` and `install` refuse until built.
2. **The team.** `codeteam-jj` becomes `ccdan`, with the checkout `~/devlop/team-ccdan/design/ccdan` unless creator
   names another.
3. **Environment.** Every `CODETEAM_<KEY>` becomes `CCDAN_<KEY>`, read from `dan.paths.env_name`.
4. **Names written into records.** `made_by` and `Made-By:` name `ccdan land`. The git identity is
   `ccdan land <ccdan@local>`. The sender and the herdr session are `ccdan`.
5. **No old name is read**, except stored history. History matches the old values through `OLD_STORED`, kept once.
6. **Names outside steps 1 to 4 keep their names** until a spec line names them.
7. **The cutover.** The set lands whole, and each member flips its own readers. Creator renames each manifest's
   `[env]` keys (`HANG_*` included), the manifest and the checkout at the team's switch. Teams switch in order: the
   pilot, aimodel, the rest.

## Why

- **Bob's rename needed a written list.** Runtime and land had built the flip, and Kong found that no ADR named the
  old and new names. A reader flipped before its writer silently reads nothing (Coord-shared #42129). So the list
  and the same-set flip are the guard against a half-renamed team.
- **History is data, not a link.** Records and commits already written carry the old names and cannot be rewritten.
  Reading them is not a compatibility link to an old program, so Bob's rule holds. Keeping the old values once in
  `dan.paths` stops them spreading as literals.
- **A bounded scope.** Launchd labels, on-disk markers and git config keys are named by running jobs and existing
  repositories. Renaming them orphans what is live, so they stay until a spec line moves each one with its own
  migration.
