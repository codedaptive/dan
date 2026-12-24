# 0147: plan-check reads saved commits only and leaves ccjin's files to G1; the audit lists only real mirror gaps

- **Status:** plan-check's saved commits and the audit are built (runtime fb5237d9a, published). Plan-check leaving
  `validation/jin/` and `.jin/` to G1 is accepted but not yet built: runtime's plan-check-jin-receipts, Orc-Dan
  #32463. Which commits are the request's own is superseded by ADR 0170: a commit is the request's own by its
  `Worktree:` or `Wuji-Request:` trailer, and an untrailered one beside them is judged its own (Orc-Dan #40826).
- **Date:** 2026-12-12
- **Who decided:**
  - Creator #32438, marked required on every team (xiu #32138; moot #63346 and #63875; aimodel #32690): "plan-check
    measures saved commits only and treats validation/jin (and .jin/) as ccjin's".
  - The audit rules come from runtime's audit-backup-mirror, in the same squash.
  - The designer wrote both into the spec as orc's sev 3 fix-forward xvxwzsmm#2 (Orc-Dan #32477).

## What changed in the spec
- **SPEC v5.5 §18 step 3, "Check receipts":**
  - Land's G1 walls check (`g1_outside_walls`) and the zone guard apply the receipt rule.
  - Plan-check judges only the request's saved commits, from the cut point to `HEAD`. It does not check unsaved or
    untracked files.
  - Plan-check calls no file under `validation/jin/` or `.jin/` outside the walls.
  - This replaces plan-check's earlier sending of `.jin/` paths to the receipt check (Coord-runtime #29270, from
    Kong's severity 1).
- **SPEC v5.5 §25 step 3, "The audit", new.** The audit lists only real gaps in the mirror:
  - a zone backup that a landing rewrote is listed as `backup behind, next push due`;
  - `main` and `candidate` are never listed as not mirrored;
  - a finished request's backup is not listed as a leftover on the remote;
  - a failed git read exits 2 and names the command.

## Why
- **Plan-check failed every request that ran Jin first.** In a request folder, `ccjin run` replaces receipts under
  `validation/jin/`. Plan-check then called those unsaved changes outside the walls, and a lead may not restore
  them, so a rerun could not pass. This was seen on xiu, moot, aimodel and dan.
- **The receipt rule is not lost.** G1's receipt rule still stands. Land's walls check applies it, and so does the
  zone guard (`share/claude-hooks/zone_guard/shell_writes_outside.py`). Both use the same rule
  (`share/codeteam_jin_receipts_passing.py`). Only plan-check, the early check against the plan, stops repeating it.
- **The audit had raised false alarms.** It flagged backups that a forced hourly push repairs, and branches the
  mirror never copies. A failed git read was taken as an empty answer, so a real gap could look clean.

- **Clarified 2026-12-12** (land #33253, Orc-Dan #33256). No decision changed.
  - "From the cut point to `HEAD`" was written for a request that had not been rebased. After a join rebases it, the
    first cut point lies before other requests' commits, so the range would list their files as this request's.
  - §18 step 3 now names the base: the cut point, or, once rebased, the point it was last rebased onto. Land's
    join-sets-record-base records that point at each rebase.
