# 0274: the no-wait clean flag is a CODETEAM_ name, a no-zone zone folder is refused, and a set row carries

- **Status:** accepted. Zonetool, loop, cli and land move the flag in one set. The other two items describe code
  already built.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed clean-no-wait-env-name (08e076c6, #55698, zonetool
  #55688), taking zonetool's and Orc's option (a); on Orc-Dan #55672 (land #55667, vmnkkuot#176), taking land's
  pick; and on zonetool's clean-lock-by-path (12661862c, Coord-zonetool #31931), where Orc chose to refuse.

## What changed in the spec

1. **zone/docs/SPEC.md, zone-clean's no-wait flag.** `ZONE_CLEAN_NO_WAIT` becomes `CODETEAM_CLEAN_NO_WAIT`. It is
   read and written only through `dan.paths.env_name`, and `zone-tool env-names` lists it. Callers move together
   in one set: zonetool's `zone.mk`, the loop scheduler's `start_zone_clean.py`, cli's `cmd_halt.py`, and land's
   `review/idle.py` with its test row. The old name is not read.
2. **zone/docs/SPEC.md, zone-clean's lock.** A zone folder whose Wuji record names no zone is refused, exit 2, and
   nothing is removed. Other folders with no zone in their record clean with no lock, as before.
3. **SPEC v5.5 §17 step 4, the set route's join.** Taking a set row is a carry. The join appends a carried row and
   prints `join <wo>: tool-check carried; <line>`.

## Why

- **The flag.** SPEC v5.5 §30 step 3 makes the prefix the rule: every `CODETEAM_<KEY>` becomes `CCDAN_<KEY>`, and
  code takes each name from `env_name`. A Dan flag outside that prefix is missed at the flip. Callers would still
  pass the old name while the readers looked for a new one, or the reverse, and `--no-wait` would silently wait.
  Kong's check found exactly that. Renaming brings the flag under the rule. Moving the callers as one set means no
  caller ever passes a name its reader does not read.
- **Option not taken:** keeping `ZONE_CLEAN_NO_WAIT` and dropping the prefix claim. That makes the flag the one
  exception to §30's rule, a second naming scheme for one variable.
- **The no-zone zone folder.** Real zone folders carry their zone, so this only catches a malformed record. Cleaning
  one with no lock could remove build output under a running ZIT, which the lock exists to prevent. Refusing costs
  nothing on a good record.
- **The carried set row.** §17 step 4 already said when the join takes a set row, and §1 principle 7 already lets a
  Tao-check record carry on a byte-identical own patch. Writing the carried row and its line down makes the join's
  output a contract the coordinators can read, as the plain carry's is.

## Not changed

- **vmnkkuot#186.** SPEC v5.5 §17 step 8 already releases only the requests a set names, and leaves unnamed requests
  in member zones alone (ADR 0176). Kong read an older copy of the spec.
