# 0259: The audit lists a zone head only when its mirror copy is missing

- **Status:** accepted.
- **Date:** 2026-12-25
- **Who decided:** the designer, on Orc-Dan's decision needed dan zone-backup-reporting (2110908f), from
  Coord-runtime's runtime-keeps-zone-heads (zone/runtime d042fc518) and Director-Dan #52679.

## What changed in the spec

SPEC v5.5 §25, "The audit": the bullet that listed a zone branch with a rewritten `refs/backup` copy as `backup
behind, next push due` is replaced by a "Zone heads" bullet:
- A zone, `zone-replay` or checkpoint ref is never listed as a leftover, as stray or as `sweep due`, and is never swept.
- A rewritten mirror copy is not listed at all.
- A local zone branch with no mirror copy after a mirror run that recorded success is listed as unmirrored.
- Whether the GitHub zone branch matches is left to the zone push's read-back and its `zone-push-<outcome>` line.

## Why

- **Keeping zone heads safe from deletion was already settled** (§5 step 6, "Protected"; creator #52217).
  runtime-keeps-zone-heads built it by leaving zone heads out of the audit entirely. The spec still listed a
  rewritten zone backup, so the two disagreed.
- **"Backup behind, next push due" asked nothing of anyone.** The hourly mirror push is forced, so the next run
  fixes a rewritten copy with no one acting. The audit's own rule is that it lists only real gaps.
- **A missing copy is a real gap, and leaving every zone head out hid one.** While building runtime-keeps-zone-heads,
  runtime found that the sweep skipped zone heads before the copy step. A missing mirror copy then stayed missing,
  and a recorded success could not show it. The audit is the one reader that catches a run which skipped a branch
  without failing.

## Options not taken

- **(a) Keep listing rewritten copies as behind.** That is a line nobody acts on, which goes against §1 principle 7
  and the audit's own only-real-gaps rule.
- **(b) List no zone head at all.** This is the code as built. It hides exactly the gap runtime found in the sweep.
- **(c) Compare against the GitHub zone branch** (Orc-Dan's pick if the designer wanted a signal). The zone push
  already reads that branch back and writes a fault line when it fails, so the audit would report the same thing a
  second time. And while Bob's Q-dan-zone-replay-canonical is open, `zone/<line>/<zone>` stays at its last
  fast-forward tip after every replay, so the comparison would fire on every zone at every publish.
